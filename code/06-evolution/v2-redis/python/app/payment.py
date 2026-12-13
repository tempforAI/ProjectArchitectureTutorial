"""【支付模块】处理支付平台的回调"""
from __future__ import annotations

import time
from decimal import Decimal

from . import fulfillment, orders, ranking
from .db import engine
from .errors import ApiError
from .util import money, ms_since


def handle_callback(order_id: int, trade_no: str, amount: Decimal) -> dict:
    """
    支付平台（微信支付、支付宝）在用户付款成功后回调这里。

    v1 的做法：在一个事务里把「改订单状态 + 加积分 + 发短信 + 建物流单」全部做完再返回。
    好处：简单，出错整体回滚。
    代价（6.3 节会看到）：
      1. 慢：两个外部调用加起来 800 毫秒，用户和支付平台都要等着；
      2. 事务里夹着外部调用：数据库连接被占住将近 1 秒，流量一大连接池就不够用；
      3. 短信已经发出去了，后面物流接口报错导致回滚，短信却收不回来，平台重试时用户会收到两条。
    """
    with engine.begin() as conn:
        o = orders.find(conn, order_id)
        if o is None:
            raise ApiError(404, "订单不存在")
        if money(amount) != o["amount"]:
            raise ApiError(400, "支付金额和订单金额不一致")

        # 幂等：支付平台没收到我们的「成功」应答时会重发回调，同一笔钱绝不能处理两次
        if not orders.mark_paid(conn, order_id, trade_no):
            return {"orderId": order_id, "status": "PAID", "duplicate": True,
                    "message": "重复的回调：这笔订单已经处理过了，直接返回成功"}

        ranking.record_sale(o["productId"], o["quantity"])     # v2 新增：热销榜 +数量

        steps = []
        t = time.perf_counter()
        points = fulfillment.add_points(conn, o)
        steps.append({"step": f"加积分 +{points}", "costMs": ms_since(t)})
        t = time.perf_counter()
        fulfillment.send_sms(conn, o)
        steps.append({"step": "发短信", "costMs": ms_since(t)})
        t = time.perf_counter()
        tracking_no = fulfillment.create_shipment(conn, o)
        steps.append({"step": f"建物流单 {tracking_no}", "costMs": ms_since(t)})
        return {"orderId": order_id, "status": "PAID", "duplicate": False, "steps": steps}
