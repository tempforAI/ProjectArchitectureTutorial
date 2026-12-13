"""
支付成功之后的三件「附属的事」：加积分、发短信、建物流单。

用户付完钱，并不需要等它们做完才能看到「支付成功」。v1 先老老实实同步做（简单、好懂）；
6.3 节会看到正是它们拖慢了下单链路，v3 把它们改成「发一条 Kafka 消息，后台慢慢做」。
"""
from __future__ import annotations

import os
import random
import time

from sqlalchemy import text

from .util import now

SMS_LATENCY = int(os.getenv("SMS_LATENCY_MS", "300")) / 1000
LOGISTICS_LATENCY = int(os.getenv("LOGISTICS_LATENCY_MS", "500")) / 1000


def add_points(conn, order: dict) -> int:
    """每消费 1 元送 1 积分（向下取整）"""
    points = int(order["amount"])
    # 先尝试累加，没有这个用户的记录再插入（SQLite 和 MySQL 都支持这种写法）
    res = conn.execute(text("UPDATE user_points SET points = points + :p WHERE user_id = :u"),
                       {"p": points, "u": order["userId"]})
    if res.rowcount == 0:
        conn.execute(text("INSERT INTO user_points (user_id, points) VALUES (:u, :p)"),
                     {"u": order["userId"], "p": points})
    return points


def send_sms(conn, order: dict) -> None:
    """调用短信平台（用 sleep 模拟一次 300 毫秒的外部调用），再记一条发送记录"""
    time.sleep(SMS_LATENCY)
    conn.execute(text("INSERT INTO notification (order_id, user_id, content, created_at) VALUES (:o, :u, :c, :t)"),
                 {"o": order["id"], "u": order["userId"], "c": f"您的订单 {order['id']} 已支付成功，我们会尽快发货",
                  "t": now()})


def create_shipment(conn, order: dict) -> str:
    """调用物流公司的下单接口（模拟 500 毫秒），拿到运单号存起来"""
    time.sleep(LOGISTICS_LATENCY)
    tracking_no = f"SF{int(time.time() * 1000)}{random.randint(100, 999)}"
    conn.execute(text("INSERT INTO shipment (order_id, tracking_no, created_at) VALUES (:o, :n, :t)"),
                 {"o": order["id"], "n": tracking_no, "t": now()})
    return tracking_no


def points_of(conn, user_id: int) -> int:
    return int(conn.execute(text("SELECT points FROM user_points WHERE user_id = :u"), {"u": user_id}).scalar() or 0)


def sms_count_of(conn, order_id: int) -> int:
    return int(conn.execute(text("SELECT COUNT(*) FROM notification WHERE order_id = :o"), {"o": order_id}).scalar())


def tracking_no_of(conn, order_id: int) -> str | None:
    return conn.execute(text("SELECT tracking_no FROM shipment WHERE order_id = :o"), {"o": order_id}).scalar()
