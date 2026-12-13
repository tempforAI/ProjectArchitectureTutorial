"""
2.1 单体架构：小饭馆的厨房

一个 FastAPI 应用里把整个下单流程做完：
下单 = 校验商品 → 检查并扣减库存 → 计算金额（满 300 减 30）→ 保存订单 → 发短信通知。
这些步骤全是普通的函数调用，在同一个进程、同一个事务里完成：
  好处：简单、快、要么全成功要么全回滚，排查问题只看一个日志。
  代价：短信功能出故障，会把下单一起拖垮；报表慢，会把下单一起拖慢（见 /admin/sms-broken 和 /reports/sales）。

注意：真实的单体不必把代码都写在一个文件里（2.2、2.3 节会把它分层、分模块），
「单体」说的是部署方式：一个进程、一个部署包、一个数据库。这里故意写在一起，让你一眼看完整个流程。

运行：uvicorn app.main:app --port 8000
"""
from __future__ import annotations

import time

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from .database import db

app = FastAPI(title="2.1 单体架构：电商下单")

# 演示开关：模拟短信服务商故障
state = {"sms_broken": False}


class ApiError(Exception):
    def __init__(self, status: int, message: str):
        self.status, self.message = status, message


@app.exception_handler(ApiError)
async def on_api_error(_: Request, e: ApiError):
    return JSONResponse(status_code=e.status, content={"error": e.message})


class ItemRequest(BaseModel):
    productId: int
    quantity: int


class PlaceOrderRequest(BaseModel):
    userId: str
    items: list[ItemRequest]


# ---------------- 商品 ----------------

@app.get("/products")
def list_products():
    return [{"id": p.id, "name": p.name, "price": p.price, "stock": db.stock[p.id]} for p in db.products.values()]


# ---------------- 下单：整个流程都在这里 ----------------
# 注意这里用的是普通 def 而不是 async def：FastAPI 会把它放到线程池里执行，
# 这样「等数据库锁」不会卡住整个事件循环，行为和 Java 版（Tomcat 线程池）一致。

@app.post("/orders")
def place_order(req: PlaceOrderRequest):
    if not req.items:
        raise ApiError(400, "购物车是空的")
    start = time.time()
    with db.transaction():
        lines, amount = [], 0
        for item in req.items:
            # 1. 校验商品（直接读商品表）
            p = db.products.get(item.productId)
            if p is None:
                raise ApiError(404, f"商品不存在：{item.productId}")
            if item.quantity <= 0:
                raise ApiError(400, "数量必须大于 0")
            # 2. 检查并扣减库存（直接改库存表）
            left = db.stock[p.id]
            if left < item.quantity:
                raise ApiError(409, f"库存不足：{p.name} 只剩 {left} 件")
            db.stock[p.id] = left - item.quantity
            lines.append({"productId": p.id, "name": p.name, "price": p.price, "quantity": item.quantity})
            amount += p.price * item.quantity
        # 3. 计算金额：满 300 减 30
        discount = 30 if amount >= 300 else 0
        # 4. 保存订单（直接写订单表）
        db.order_seq += 1
        order = {"id": db.order_seq, "userId": req.userId, "lines": lines, "amount": amount,
                 "discount": discount, "total": amount - discount, "status": "CREATED"}
        db.orders[order["id"]] = order
        # 5. 发短信通知：也是一个普通的函数调用，失败了整个事务回滚
        send_sms(req.userId, f"您的订单 {order['id']} 已创建，应付 {order['total']} 元")
    print(f"[下单] 订单 {order['id']} 完成，耗时 {(time.time() - start) * 1000:.0f} ms")
    return order


def send_sms(user_id: str, text: str) -> None:
    if state["sms_broken"]:
        # 短信服务商挂了：异常一路抛上去，库存扣减和订单都会被回滚
        raise ApiError(503, "短信服务不可用，下单失败（整个事务已回滚）")
    db.notifications.append(f"给 {user_id} 发短信：{text}")


@app.get("/orders/{order_id}")
def get_order(order_id: int):
    order = db.orders.get(order_id)
    if order is None:
        raise ApiError(404, f"订单不存在：{order_id}")
    return order


@app.get("/notifications")
def notifications():
    return db.notifications


# ---------------- 报表：和下单共用同一个数据库 ----------------

@app.get("/reports/sales")
def sales_report(seconds: float = 2):
    """
    销售报表。模拟一条很重的统计 SQL：执行期间一直占着数据库锁（seconds 秒）。
    它在单体里和下单共用一个数据库、一个进程，所以它慢的时候，下单也只能排队等。
    """
    start = time.time()
    with db.transaction():
        time.sleep(seconds)
        revenue = sum(o["total"] for o in db.orders.values())
        return {"orders": len(db.orders), "revenue": revenue, "costMs": int((time.time() - start) * 1000)}


# ---------------- 演示用的管理接口 ----------------

@app.post("/admin/sms-broken")
def set_sms_broken(broken: bool):
    state["sms_broken"] = broken
    return {"smsBroken": broken}


@app.post("/admin/reset")
def reset():
    state["sms_broken"] = False
    db.reset()
    return {"message": "数据已重置"}
