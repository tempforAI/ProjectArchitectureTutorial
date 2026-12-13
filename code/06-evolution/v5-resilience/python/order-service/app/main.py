"""
订单服务（Python / FastAPI 版）：下单、支付回调，v3 的三个履约消费者（积分、短信、物流），
以及 v5 新增的秒杀（Redis 预扣 + Kafka 异步落库）。调库存服务的扣减加了熔断器（见 clients.py）。

按绞杀者模式一块一块往外拆：这一版先拆商品和库存，履约暂时还留在订单服务里，
等它真的需要独立扩容或者换团队维护时，再拆成履约服务。消费者本来就是靠 Kafka 解耦的，到时候搬家很容易。
"""
from __future__ import annotations

import logging
import time
from contextlib import asynccontextmanager
from decimal import Decimal

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from . import clients, consumers, events, fulfillment, orders, payment, seckill
from .db import engine, init_db
from .errors import ApiError
from .util import ms_since

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s [%(name)s] %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    events.ensure_topic()
    consumers.start()
    seckill.start()
    yield
    consumers.stop()
    seckill.stop()


app = FastAPI(title="订单服务", lifespan=lifespan)


@app.exception_handler(ApiError)
async def api_error_handler(_: Request, e: ApiError):
    return JSONResponse({"error": e.message}, status_code=e.status)


class OrderRequest(BaseModel):
    userId: int
    productId: int
    quantity: int = 1


class GrabRequest(BaseModel):
    userId: int
    productId: int


class PaymentCallback(BaseModel):
    orderId: int
    tradeNo: str
    amount: Decimal


@app.post("/orders")
def place_order(req: OrderRequest):
    start = time.perf_counter()
    body = orders.place_order(req.userId, req.productId, req.quantity)
    return {**body, "costMs": ms_since(start)}


@app.get("/orders/{oid}")
def get_order(oid: int):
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
def payment_callback(cb: PaymentCallback):
    start = time.perf_counter()
    body = payment.handle_callback(cb.orderId, cb.tradeNo, cb.amount)
    return {**body, "costMs": ms_since(start)}


# ---------------- v5 新增：秒杀 ----------------

@app.post("/seckill/orders", status_code=202)
def seckill_grab(req: GrabRequest):
    """抢购。返回 202 Accepted：请求收下了，订单还在生成"""
    return seckill.grab(req.userId, req.productId)


@app.get("/seckill/requests/{request_id}")
def seckill_status(request_id: int):
    return seckill.status(request_id)


@app.post("/admin/seckill/{product_id}/warmup")
def seckill_warmup(product_id: int):
    """秒杀开始前由运营调用：把库存预热进 Redis"""
    return seckill.warmup(product_id)


# ---------------- 演示用的管理接口（真实项目里不会通过公网网关暴露，还要加权限控制） ----------------

@app.post("/admin/orders/{oid}/republish")
def republish(oid: int):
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
    fulfillment.set_logistics_up(up)
    return {"logisticsUp": up}


@app.post("/admin/fail-after-deduct")
def fail_after_deduct(on: bool):
    """v4 新增：模拟「库存扣完以后订单服务出错」，用来演示补偿"""
    orders.fail_after_deduct = on
    return {"failAfterDeduct": on}


@app.get("/stats")
def stats():
    return {"consumers": consumers.stats(), "seckill": seckill.stats(),
            "breakers": {"inventory": clients.inventory_breaker.state}}
