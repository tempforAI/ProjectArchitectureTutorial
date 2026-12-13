"""
电商下单系统 v3（Python / FastAPI 版）：单体 + MySQL + Redis + Kafka。

对应正文：chapters/06-evolution/03-add-kafka.md

和 v2 相比：支付回调只改订单状态、发一条「订单已支付」消息就返回；
积分、短信、物流由三个 Kafka 消费者在后台幂等地处理。新增两个演示用的管理接口。

所有功能都在这一个进程里，按业务分成几个模块文件（catalog、inventory、orders、payment、fulfillment），
模块之间只调用对方的函数，不直接改对方的表。这就是「模块化单体」，v4 拆服务时沿着模块边界切开。
"""
from __future__ import annotations

import logging
import time
from contextlib import asynccontextmanager
from decimal import Decimal

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from . import catalog, consumers, events, fulfillment, orders, payment, product_cache, ranking, redis_stock
from .db import engine, init_db
from .errors import ApiError
from .util import ms_since

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s [%(name)s] %(message)s")


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    redis_stock.warmup()      # v2：启动时把库存从数据库加载进 Redis
    events.ensure_topic()     # v3 新增：建主题（已存在就跳过）
    consumers.start()         # v3 新增：启动积分、短信、物流三个消费者线程
    yield
    consumers.stop()


app = FastAPI(title="电商下单系统 v3：单体 + Redis + Kafka", lifespan=lifespan)


@app.exception_handler(ApiError)
async def api_error_handler(_: Request, e: ApiError):
    return JSONResponse({"error": e.message}, status_code=e.status)


class OrderRequest(BaseModel):
    userId: int
    productId: int
    quantity: int = 1


class ProductUpdate(BaseModel):
    name: str
    price: Decimal


class PaymentCallback(BaseModel):
    orderId: int
    tradeNo: str
    amount: Decimal


# 下面的接口都用普通 def（不是 async def）：数据库驱动是同步的，
# FastAPI 会把它们放进线程池执行，不会卡住其他请求。

@app.get("/products")
def list_products():
    return catalog.list_all()


@app.get("/products/ranking")          # 要写在 /products/{pid} 前面，否则 ranking 会被当成商品 id
def sales_ranking(top: int = 5):
    """v2 新增：热销排行榜，数据在 Redis 的 Sorted Set 里"""
    return ranking.top(top)


@app.get("/products/{pid}")
def product_detail(pid: int, nocache: bool = False):
    start = time.perf_counter()
    body = catalog.detail(pid, use_cache=not nocache)
    return {**body, "costMs": ms_since(start)}


@app.put("/products/{pid}")
def update_product(pid: int, body: ProductUpdate):
    """v2 新增：后台改商品名称和价格，用来演示「先改数据库再删缓存」"""
    catalog.update(pid, body.name, body.price)
    return {"message": "已更新数据库并删除缓存，下次读取会从数据库加载最新数据"}


@app.get("/stats")
def stats():
    """v2 新增：几个计数器，让你看到 Redis 替数据库挡掉了多少请求"""
    return {"dbDetailQueries": product_cache.db_queries(), "ordersRejectedByRedis": redis_stock.rejected_count(),
            "consumers": consumers.stats()}     # v3 新增：每个消费者处理了几条、跳过了几条重复的


@app.post("/orders")
def place_order(req: OrderRequest):
    start = time.perf_counter()
    body = orders.place_order(req.userId, req.productId, req.quantity)
    return {**body, "costMs": ms_since(start)}


@app.get("/orders/{oid}")
def get_order(oid: int):
    """订单详情，顺便带上支付之后那几件事的结果：积分、短信、物流单号"""
    with engine.connect() as conn:
        o = orders.find(conn, oid)
        if o is None:
            raise ApiError(404, "订单不存在")
        o = {"orderId": o.pop("id"), **o}
        return {**o, "userPoints": fulfillment.points_of(conn, o["userId"]),
                "smsSent": fulfillment.sms_count_of(conn, oid), "trackingNo": fulfillment.tracking_no_of(conn, oid)}


@app.get("/users/{uid}/points")
def user_points(uid: int):
    with engine.connect() as conn:
        return {"userId": uid, "points": fulfillment.points_of(conn, uid)}


@app.post("/payments/callback")
def payment_callback(cb: PaymentCallback, mode: str = "async"):
    """v3：默认异步（发消息就返回）；?mode=sync 走老路同步处理，用来对比响应时间"""
    start = time.perf_counter()
    body = payment.handle_callback(cb.orderId, cb.tradeNo, cb.amount, sync=(mode == "sync"))
    return {**body, "costMs": ms_since(start)}


# ---------------- v3 新增：两个演示用的管理接口（真实项目里要加权限控制） ----------------

@app.post("/admin/orders/{oid}/republish")
def republish(oid: int):
    """把某个已支付订单的事件再发一次，用来验证消费者的幂等"""
    with engine.connect() as conn:
        o = orders.find(conn, oid)
    if o is None:
        raise ApiError(404, "订单不存在")
    if o["status"] != "PAID":
        raise ApiError(409, "订单还没支付")
    events.publish(events.event_of(o))
    return {"message": f"已重新发送事件 ORDER_PAID:{oid}"}


@app.post("/admin/logistics")
def logistics(up: bool):
    """模拟物流公司接口挂掉 / 恢复：POST /admin/logistics?up=false"""
    fulfillment.set_logistics_up(up)
    return {"logisticsUp": up}
