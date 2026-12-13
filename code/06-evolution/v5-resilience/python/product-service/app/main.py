"""
商品服务（Python / FastAPI 版）：管商品的名称、价格、描述。
v5：详情页要调两个依赖，库存服务和推荐服务（新增）。两个调用都加了熔断器，失败时各自降级。
"""
from __future__ import annotations

import os
from contextlib import asynccontextmanager
from decimal import ROUND_HALF_UP, Decimal

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy import text

from .breaker import BreakerOpenError, CircuitBreaker
from .db import engine, init_db
from .errors import ApiError

# 库存服务的地址。生产环境一般写服务名，由 Nacos / Kubernetes 解析成具体实例
INVENTORY_URL = os.getenv("INVENTORY_URL", "http://localhost:8003")
RECOMMENDATION_URL = os.getenv("RECOMMENDATION_URL", "http://localhost:8004")
# 调别的服务一定要设超时：连接 0.3 秒，总共最多 0.8 秒。绝不能无限等
_inventory = httpx.Client(base_url=INVENTORY_URL, timeout=httpx.Timeout(0.8, connect=0.3))
# 推荐是非核心功能，超时给得更狠：0.3 秒
_recommendation = httpx.Client(base_url=RECOMMENDATION_URL, timeout=httpx.Timeout(0.3, connect=0.2))

# v5 新增：两个熔断器，规则和 Java 版的 Resilience4j 配置一样
inventory_breaker = CircuitBreaker("库存服务")
recommendation_breaker = CircuitBreaker("推荐服务")
FALLBACK_RECOMMENDATIONS = [1, 2, 3]     # 降级用的「默认热门」，真实系统里是定时算好放在本地缓存里的


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(title="商品服务", lifespan=lifespan)


@app.exception_handler(ApiError)
async def api_error_handler(_: Request, e: ApiError):
    return JSONResponse({"error": e.message}, status_code=e.status)


def _money(v) -> Decimal:
    return Decimal(str(v)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _get_stock(product_id: int) -> int:
    r = _inventory.get(f"/inventory/{product_id}")
    r.raise_for_status()
    return r.json()["stock"]


def stock_of(product_id: int) -> tuple[int | None, str | None]:
    """
    查库存。v4 只有超时；v5 在超时外面再包一层熔断器。
    只有超时的问题：库存服务变慢时，每个请求都要白等 0.8 秒才失败，大促时几千个请求一起白等，
    商品服务的线程全被占住，自己也被拖垮了（这就是雪崩）。熔断器打开后直接返回降级结果，几毫秒就结束。
    """
    try:
        return inventory_breaker.call(_get_stock, product_id), None
    except BreakerOpenError:
        return None, "库存服务熔断中，直接降级"            # 根本没发请求
    except httpx.HTTPError:
        return None, "库存服务暂时不可用"


def _get_recommendations(product_id: int) -> list[int]:
    r = _recommendation.get(f"/recommendations/{product_id}")
    r.raise_for_status()
    return r.json()["productIds"]


def recommend(product_id: int) -> tuple[list[int], str]:
    """推荐：失败、超时、熔断一律返回默认热门，用户几乎感觉不到"""
    try:
        return recommendation_breaker.call(_get_recommendations, product_id), "recommendation-service"
    except (BreakerOpenError, httpx.HTTPError):
        return FALLBACK_RECOMMENDATIONS, "fallback"


@app.get("/products")
def list_products():
    with engine.connect() as conn:
        rows = conn.execute(text("SELECT id, name, price FROM product ORDER BY id")).mappings().all()
    return [{"id": r["id"], "name": r["name"], "price": _money(r["price"])} for r in rows]


@app.get("/products/{pid}")
def detail(pid: int, withStock: bool = True):     # noqa: N803  参数名和 Java 版保持一致
    """
    商品详情 = 商品服务自己的数据 + 库存服务的库存。
    以前一条 SQL JOIN 就拿到了，拆开以后要多一次网络调用（这就是「数据分家」的代价）。
    withStock=false 给订单服务用：它只要价格，不要库存，省一次调用。
    """
    with engine.connect() as conn:
        r = conn.execute(text("SELECT id, name, price, description FROM product WHERE id = :i"),
                         {"i": pid}).mappings().first()
    if r is None:
        raise ApiError(404, "商品不存在")
    body = {"id": r["id"], "name": r["name"], "price": _money(r["price"]), "description": r["description"]}
    if withStock:            # 订单服务查价格时传 false，不需要库存和推荐
        stock, error = stock_of(pid)
        body["stock"] = stock
        if error:
            # 库存服务挂了或熔断了：商品详情照样能看，只是库存显示「暂时无法获取」
            body["stockError"] = error
        ids, source = recommend(pid)
        with engine.connect() as conn:
            body["recommendations"] = [
                conn.execute(text("SELECT name FROM product WHERE id = :i"), {"i": i}).scalar() or "?"
                for i in ids if i != pid]
        body["recommendationSource"] = source
        body["breakers"] = {"inventory": inventory_breaker.state, "recommendation": recommendation_breaker.state}
    body["servedBy"] = "product-service"
    return body
