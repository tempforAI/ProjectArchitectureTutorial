"""【支付】支付回调：和 v3 一样，改状态 + 发「订单已支付」消息就返回（v2 的热销榜这一版省略了）"""
from __future__ import annotations

import time
from decimal import Decimal

from . import events, orders
from .db import engine
from .errors import ApiError
from .util import money, ms_since


def handle_callback(order_id: int, trade_no: str, amount: Decimal) -> dict:
    with engine.begin() as conn:
        o = orders.find(conn, order_id)
        if o is None:
            raise ApiError(404, "订单不存在")
        if money(amount) != o["amount"]:
            raise ApiError(400, "支付金额和订单金额不一致")
        if o["status"] in ("PENDING", "CANCELLED"):
            raise ApiError(409, f"订单状态是 {o['status']}，不能支付")
        first = orders.mark_paid(conn, order_id, trade_no)
    t = time.perf_counter()
    events.publish(events.event_of(o))
    return {"orderId": order_id, "status": "PAID", "duplicate": not first,
            "steps": [{"step": "发送「订单已支付」消息到 Kafka", "costMs": ms_since(t)}]}
