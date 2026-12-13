"""【支付模块】处理支付平台的回调"""
from __future__ import annotations

import time
from decimal import Decimal

from . import consumers, events, orders, ranking
from .db import engine
from .errors import ApiError
from .util import money, ms_since


def handle_callback(order_id: int, trade_no: str, amount: Decimal, sync: bool = False) -> dict:
    """
    支付回调。v3 的主流程只做「必须马上做」的事：
      1. 一个很短的事务：把订单改成已支付（幂等）；
      2. 热销榜 +数量（Redis，微秒级）；
      3. 发一条「订单已支付」消息到 Kafka，等 Kafka 确认收到（几毫秒）；
      4. 立刻返回成功。积分、短信、物流由三个消费者在后台各自处理。

    和 v1 / v2 比：外部调用不在事务里了，事务只有一条 UPDATE；
    物流接口慢了、挂了，支付回调完全不受影响。

    sync=True 时走老路（同步调用三个处理函数），只用来对比响应时间。
    """
    with engine.begin() as conn:                      # 事务里只有「查订单 + 一条 UPDATE」
        o = orders.find(conn, order_id)
        if o is None:
            raise ApiError(404, "订单不存在")
        if money(amount) != o["amount"]:
            raise ApiError(400, "支付金额和订单金额不一致")
        first = orders.mark_paid(conn, order_id, trade_no)
    if first:
        ranking.record_sale(o["productId"], o["quantity"])
    ev = events.event_of(o)

    steps: list[dict] = []
    if sync:
        _step(steps, "加积分", lambda: consumers.handle_points(ev))
        _step(steps, "发短信", lambda: consumers.handle_sms(ev))
        _step(steps, "建物流单", lambda: consumers.handle_logistics(ev))
    else:
        # 重复回调也再发一次：第一次可能「改了状态但消息没发出去」（比如发送时 Kafka 刚好超时）。
        # 消费者是幂等的，多发一次没有副作用；少发一次，用户就收不到货。
        _step(steps, "发送「订单已支付」消息到 Kafka", lambda: events.publish(ev) or True)
    return {"orderId": order_id, "status": "PAID", "duplicate": not first, "mode": "sync" if sync else "async",
            "steps": steps}


def _step(steps: list[dict], name: str, action) -> None:
    t = time.perf_counter()
    done = action()
    steps.append({"step": name if done else name + "（已处理过，跳过）", "costMs": ms_since(t)})
