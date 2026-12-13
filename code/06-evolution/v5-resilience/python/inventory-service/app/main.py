"""
库存服务（Python / FastAPI 版）：从单体里拆出来的第二个服务（第一个是商品服务）。
它只管一件事：每件商品还剩多少。有自己的数据库，别的服务只能调它的接口。

拆成服务以后，扣库存从「同一个事务里的一条 UPDATE」变成了「一次网络调用」。
网络调用会超时、会重试，所以扣减和释放都必须幂等，靠的是 inventory_log 表（以订单号为主键）。
"""
from __future__ import annotations

from contextlib import asynccontextmanager
from datetime import datetime

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from . import chaos
from .db import engine, init_db
from .errors import ApiError


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(title="库存服务", lifespan=lifespan)


@app.exception_handler(ApiError)
async def api_error_handler(_: Request, e: ApiError):
    return JSONResponse({"error": e.message}, status_code=e.status)


class StockChange(BaseModel):
    orderId: int
    productId: int
    quantity: int


def _now() -> datetime:
    return datetime.now().replace(microsecond=0)


def _stock_of(conn, product_id: int) -> int | None:
    return conn.execute(text("SELECT stock FROM inventory WHERE product_id = :p"), {"p": product_id}).scalar()


def _status_of(conn, order_id: int) -> str | None:
    return conn.execute(text("SELECT status FROM inventory_log WHERE order_id = :o"), {"o": order_id}).scalar()


def deduct(order_id: int, product_id: int, quantity: int) -> str:
    """为某个订单扣库存。返回 DEDUCTED（这次扣了）或 ALREADY_DEDUCTED（重复请求）。库存不足、订单已取消抛 409"""
    try:
        with engine.begin() as conn:
            st = _status_of(conn, order_id)
            if st == "DEDUCTED":
                return "ALREADY_DEDUCTED"
            if st == "RELEASED":
                # 「取消」比「扣减」先到（比如扣减请求在网络里堵了很久）：不能再扣，否则这份库存永远还不回来
                raise ApiError(409, "订单已取消，不能再扣库存")
            # 先插流水：订单号是主键，两个相同的请求同时到，只有一个能插进去
            conn.execute(text("INSERT INTO inventory_log (order_id, product_id, quantity, status, updated_at) "
                              "VALUES (:o, :p, :q, 'DEDUCTED', :t)"),
                         {"o": order_id, "p": product_id, "q": quantity, "t": _now()})
            # 还是 v1 那条带条件的 UPDATE，防超卖
            res = conn.execute(text("UPDATE inventory SET stock = stock - :q WHERE product_id = :p AND stock >= :q"),
                               {"q": quantity, "p": product_id})
            if res.rowcount == 0:
                raise ApiError(409, "库存不足")      # 抛出异常，整个事务回滚，流水也没了
            return "DEDUCTED"
    except IntegrityError:
        return "ALREADY_DEDUCTED"                  # 并发的重复请求，另一个已经扣了


def release(order_id: int, product_id: int, quantity: int) -> str:
    """
    订单失败时的补偿：把扣掉的库存还回去。返回：
      RELEASED 这次还了；ALREADY_RELEASED 之前还过；NOTHING_TO_RELEASE 根本没扣过（只留一条占位记录）
    """
    try:
        with engine.begin() as conn:
            st = _status_of(conn, order_id)
            if st is None:
                # 「空回滚」：扣减请求可能还在路上。留一条 RELEASED 占位，之后它再到就会被拒绝
                conn.execute(text("INSERT INTO inventory_log (order_id, product_id, quantity, status, updated_at) "
                                  "VALUES (:o, :p, :q, 'RELEASED', :t)"),
                             {"o": order_id, "p": product_id, "q": quantity, "t": _now()})
                return "NOTHING_TO_RELEASE"
            if st == "RELEASED":
                return "ALREADY_RELEASED"
            res = conn.execute(text("UPDATE inventory_log SET status = 'RELEASED', updated_at = :t "
                                    "WHERE order_id = :o AND status = 'DEDUCTED'"), {"t": _now(), "o": order_id})
            if res.rowcount == 1:
                qty = conn.execute(text("SELECT quantity FROM inventory_log WHERE order_id = :o"),
                                   {"o": order_id}).scalar()
                conn.execute(text("UPDATE inventory SET stock = stock + :q WHERE product_id = :p"),
                             {"q": qty, "p": product_id})
            return "RELEASED"
    except IntegrityError:
        return "ALREADY_RELEASED"


# 库存服务的接口只给内部服务调用，网关不对外暴露 /inventory/**

@app.get("/inventory/{product_id}")
def stock(product_id: int):
    chaos.apply()
    with engine.connect() as conn:
        s = _stock_of(conn, product_id)
    if s is None:
        raise ApiError(404, "没有这个商品的库存")
    return {"productId": product_id, "stock": s}


@app.post("/inventory/deduct")
def deduct_api(req: StockChange):
    chaos.apply()
    result = deduct(req.orderId, req.productId, req.quantity)
    with engine.connect() as conn:
        return {"orderId": req.orderId, "result": result, "stock": _stock_of(conn, req.productId)}


@app.post("/inventory/release")
def release_api(req: StockChange):
    chaos.apply()
    result = release(req.orderId, req.productId, req.quantity)
    with engine.connect() as conn:
        return {"orderId": req.orderId, "result": result, "stock": _stock_of(conn, req.productId)}


@app.post("/chaos")
def set_chaos(latencyMs: int = 0, fail: bool = False):     # noqa: N803  参数名和 Java 版保持一致
    """v5 新增：故障注入，只为演示。网关通过 /chaos/inventory 转到这里"""
    chaos.latency_ms, chaos.fail = latencyMs, fail
    return {"latencyMs": latencyMs, "fail": fail}
