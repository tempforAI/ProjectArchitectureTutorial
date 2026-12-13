"""
电商下单系统 v1（Python / FastAPI 版）：一个单体应用 + 一个数据库。

对应正文：chapters/06-evolution/01-day-one-monolith.md

所有功能都在这一个进程里，按业务分成几个模块文件（catalog、inventory、orders、payment、fulfillment），
模块之间只调用对方的函数，不直接改对方的表。这就是「模块化单体」，v4 拆服务时沿着模块边界切开。
"""
from __future__ import annotations

import time
from decimal import Decimal

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from . import catalog, fulfillment, orders, payment
from .db import engine, init_db
from .errors import ApiError
from .util import ms_since

app = FastAPI(title="电商下单系统 v1：单体")
init_db()


@app.exception_handler(ApiError)
async def api_error_handler(_: Request, e: ApiError):
    return JSONResponse({"error": e.message}, status_code=e.status)


class OrderRequest(BaseModel):
    userId: int
    productId: int
    quantity: int = 1


class PaymentCallback(BaseModel):
    orderId: int
    tradeNo: str
    amount: Decimal


# 下面的接口都用普通 def（不是 async def）：数据库驱动是同步的，
# FastAPI 会把它们放进线程池执行，不会卡住其他请求。

@app.get("/products")
def list_products():
    return catalog.list_all()


@app.get("/products/{pid}")
def product_detail(pid: int):
    start = time.perf_counter()
    body = catalog.detail(pid)
    return {**body, "source": "db", "costMs": ms_since(start)}    # v1 永远从数据库来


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
def payment_callback(cb: PaymentCallback):
    start = time.perf_counter()
    body = payment.handle_callback(cb.orderId, cb.tradeNo, cb.amount)
    return {**body, "costMs": ms_since(start)}
