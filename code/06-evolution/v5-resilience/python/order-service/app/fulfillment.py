"""
支付成功之后的三件「附属的事」：加积分、发短信、建物流单。

v3：它们不再由支付回调直接调用，而是由三个 Kafka 消费者（consumers.py）收到「订单已支付」事件后各自调用。
参数也从订单换成了事件：消费者只依赖事件里的数据，不需要再回头查订单表。
"""
from __future__ import annotations

import os
import random
import time
from decimal import Decimal

from sqlalchemy import text

from .util import now

SMS_LATENCY = int(os.getenv("SMS_LATENCY_MS", "300")) / 1000
LOGISTICS_LATENCY = int(os.getenv("LOGISTICS_LATENCY_MS", "500")) / 1000
_logistics_up = True          # 演示用：模拟物流公司接口挂掉


def set_logistics_up(up: bool) -> None:
    global _logistics_up
    _logistics_up = up


def add_points(conn, ev: dict) -> int:
    """每消费 1 元送 1 积分（向下取整）"""
    points = int(Decimal(str(ev["amount"])))   # 事件里金额是字符串
    # 先尝试累加，没有这个用户的记录再插入（SQLite 和 MySQL 都支持这种写法）
    res = conn.execute(text("UPDATE user_points SET points = points + :p WHERE user_id = :u"),
                       {"p": points, "u": ev["userId"]})
    if res.rowcount == 0:
        conn.execute(text("INSERT INTO user_points (user_id, points) VALUES (:u, :p)"),
                     {"u": ev["userId"], "p": points})
    return points


# v3：每件事拆成「调外部接口」和「写数据库」两半。外部调用放在数据库事务外面，
# 不然一次 500 毫秒的调用会把数据库连接和锁占住 500 毫秒（v1 支付回调的老毛病）。

def call_sms_platform(ev: dict) -> None:
    """调用短信平台（用 sleep 模拟一次 300 毫秒的外部调用）"""
    time.sleep(SMS_LATENCY)


def record_sms(conn, ev: dict) -> None:
    """记一条短信发送记录"""
    conn.execute(text("INSERT INTO notification (order_id, user_id, content, created_at) VALUES (:o, :u, :c, :t)"),
                 {"o": ev["orderId"], "u": ev["userId"], "c": f"您的订单 {ev['orderId']} 已支付成功，我们会尽快发货",
                  "t": now()})


def call_logistics_company(ev: dict) -> str:
    """调用物流公司的下单接口（模拟 500 毫秒），返回运单号。演示「接口挂了」时抛异常"""
    time.sleep(LOGISTICS_LATENCY)
    if not _logistics_up:
        raise RuntimeError("物流公司接口超时")
    return f"SF{int(time.time() * 1000)}{random.randint(100, 999)}"


def record_shipment(conn, ev: dict, tracking_no: str) -> None:
    """把运单号存起来"""
    conn.execute(text("INSERT INTO shipment (order_id, tracking_no, created_at) VALUES (:o, :n, :t)"),
                 {"o": ev["orderId"], "n": tracking_no, "t": now()})


def points_of(conn, user_id: int) -> int:
    return int(conn.execute(text("SELECT points FROM user_points WHERE user_id = :u"), {"u": user_id}).scalar() or 0)


def sms_count_of(conn, order_id: int) -> int:
    return int(conn.execute(text("SELECT COUNT(*) FROM notification WHERE order_id = :o"), {"o": order_id}).scalar())


def tracking_no_of(conn, order_id: int) -> str | None:
    return conn.execute(text("SELECT tracking_no FROM shipment WHERE order_id = :o"), {"o": order_id}).scalar()
