"""
订单系统（新系统，说 JSON）。它不知道 ERP 在哪、说什么协议，只知道「找总线，调 inventory.xxx」。
注意：扣库存和写订单不在同一个数据库里了，没有本地事务可用。
下单中途失败时，要自己调用 inventory.release 把已经扣掉的库存还回去（补偿）。
"""
import itertools
import json
import os
import threading
import urllib.error
import urllib.request

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel

BUS_URL = os.environ.get("BUS_URL", "http://localhost:8000")

app = FastAPI(title="订单系统（JSON）")
orders: dict[int, dict] = {}
ids = itertools.count(1)
lock = threading.Lock()


class BusError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status


def bus(service: str, body: dict) -> dict:
    """所有对外调用都走总线：POST {BUS_URL}/bus/call/{service}"""
    req = urllib.request.Request(f"{BUS_URL}/bus/call/{service}", data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as e:
        raise BusError(e.code, json.loads(e.read() or b"{}").get("error", "总线调用失败")) from e
    except (urllib.error.URLError, OSError) as e:
        raise BusError(503, "总线不可用") from e


class ItemDto(BaseModel):
    productId: int
    quantity: int


class PlaceOrderRequest(BaseModel):
    userId: str
    items: list[ItemDto] = []


@app.post("/orders")
def place_order(req: PlaceOrderRequest):
    if not req.items:
        raise HTTPException(400, "购物车是空的")
    reserved, lines = [], []
    try:
        for it in req.items:
            p = bus("inventory.getProduct", {"productId": it.productId})
            r = bus("inventory.reserve", {"productId": it.productId, "quantity": it.quantity})
            if not r["ok"]:
                raise HTTPException(409, f"库存不足：{p['name']} 只剩 {r['left']} 件")
            reserved.append(it)
            lines.append({"productId": it.productId, "name": p["name"], "price": p["price"], "quantity": it.quantity})
    except (HTTPException, BusError) as e:
        for it in reserved:                     # 补偿：把前面扣掉的库存还回去
            try:
                bus("inventory.release", {"productId": it.productId, "quantity": it.quantity})
            except BusError:
                print(f"[order] 补偿失败，需要人工处理：商品 {it.productId} × {it.quantity}", flush=True)
        if isinstance(e, BusError):
            status = 404 if e.status == 404 else 503
            raise HTTPException(status, str(e) if status == 404 else f"下单失败：{e}") from e
        raise
    amount = sum(l["price"] * l["quantity"] for l in lines)
    discount = 30 if amount >= 300 else 0
    with lock:
        order = {"id": next(ids), "userId": req.userId, "lines": lines, "amount": amount, "discount": discount,
                 "total": amount - discount, "status": "CREATED"}
        orders[order["id"]] = order
    print(f"[order] 订单 {order['id']} 已创建，应付 {order['total']}", flush=True)
    return order


@app.get("/orders/{order_id}")
def get_order(order_id: int):
    if order_id not in orders:
        raise HTTPException(404, f"订单不存在：{order_id}")
    return orders[order_id]


@app.post("/admin/reset")
def reset():
    global ids
    with lock:
        orders.clear()
        ids = itertools.count(1)
    return {"message": "订单已重置"}


@app.exception_handler(HTTPException)
async def http_error(_request, exc: HTTPException):
    return JSONResponse(status_code=exc.status_code, content={"error": exc.detail})
