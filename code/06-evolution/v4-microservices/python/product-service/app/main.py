"""
商品服务（Python / FastAPI 版）：管商品的名称、价格、描述。读多写少，大促时要扩到很多台，所以单独拆出来。
（v2 的 Redis 商品缓存应该跟着它走；示例为了聚焦「拆分」本身，这一版先省略了缓存。）
"""
from __future__ import annotations

import os
from contextlib import asynccontextmanager
from decimal import ROUND_HALF_UP, Decimal

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy import text

from .db import engine, init_db
from .errors import ApiError

# 库存服务的地址。生产环境一般写服务名，由 Nacos / Kubernetes 解析成具体实例
INVENTORY_URL = os.getenv("INVENTORY_URL", "http://localhost:8003")
# 调别的服务一定要设超时：连接 0.3 秒，总共最多 0.8 秒。绝不能无限等
_inventory = httpx.Client(base_url=INVENTORY_URL, timeout=httpx.Timeout(0.8, connect=0.3))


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


def stock_of(product_id: int) -> int | None:
    """查库存；库存服务不可用时返回 None，由调用方决定怎么降级"""
    try:
        r = _inventory.get(f"/inventory/{product_id}")
        r.raise_for_status()
        return r.json()["stock"]
    except httpx.HTTPError:
        return None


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
    if withStock:
        stock = stock_of(pid)
        body["stock"] = stock
        if stock is None:
            # 库存服务挂了：商品详情照样能看，只是库存显示「暂时无法获取」。这是最朴素的降级
            body["stockError"] = "库存服务暂时不可用"
    body["servedBy"] = "product-service"
    return body
