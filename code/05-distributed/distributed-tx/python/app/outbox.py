"""
方案一：本地消息表（Transactional Outbox）+ 消息投递 + 消费者去重

场景：下单成功后，积分服务要给用户加积分（1 元 = 1 积分）。订单库和积分库是两个库。

- 反面教材 create_order_naive：先提交订单，再直接发 Kafka。发消息失败，订单在、积分永远不加。
- 正确做法 create_order_outbox：订单和「待发消息」写进同一个库、同一个本地事务；
  后台投递任务（relay）把待发消息发到 Kafka，发成功再标记 SENT，失败就下一轮重试。
- 积分服务消费消息时用 event_id 去重（5.3 的消费记录表），因为投递任务可能重复发。
"""
from __future__ import annotations

import asyncio
import json
import os
import sqlite3
import uuid

from aiokafka import AIOKafkaConsumer, AIOKafkaProducer
from aiokafka.admin import AIOKafkaAdminClient, NewTopic
from aiokafka.errors import TopicAlreadyExistsError

from .db import order_db, points_db, one

KAFKA_BOOTSTRAP = os.getenv("KAFKA_BOOTSTRAP", "localhost:9092")
# Java 版和 Python 版可能连同一个 Kafka，各用各的 topic，免得互相消费对方的消息
TOPIC = "py.order-created"
RELAY_INTERVAL_SECONDS = 0.5

producer: AIOKafkaProducer | None = None

# 投递任务的「故障开关」，用来演示：ok 正常 / fail 发送失败（比如 Kafka 挂了）/ duplicate 发出去了但没来得及标记
relay_mode = "ok"
stats = {"duplicatesSkipped": 0}


class SendFailed(Exception):
    pass


# ---------------------------------------------------------------------------
# 订单服务这一侧
# ---------------------------------------------------------------------------
async def create_order_naive(user_id: int, amount: int, fail_send: bool) -> dict:
    """❌ 先提交订单，再直接发消息。两步之间没有任何保证"""
    order_id = order_db.execute("INSERT INTO orders(user_id, amount, status, kind) VALUES (?, ?, 'CREATED', 'naive')",
                                (user_id, amount)).lastrowid     # 自动提交：订单已经落库了
    event = {"eventId": uuid.uuid4().hex, "orderId": order_id, "userId": user_id, "points": amount}
    if fail_send:
        # 模拟：Kafka 刚好不可用 / 网络抖动 / 进程在这一行被 kill。订单已经提交，消息却没发出去
        raise SendFailed(f"订单 {order_id} 已提交，但消息发送失败：积分永远不会加了")
    await producer.send_and_wait(TOPIC, json.dumps(event).encode())
    return {"orderId": order_id, "message": "下单成功，消息已直接发送"}


def create_order_outbox(user_id: int, amount: int) -> dict:
    """✅ 订单 + 待发消息，同一个本地事务。不碰 Kafka，所以 Kafka 挂了也不影响下单"""
    event_id = uuid.uuid4().hex
    order_db.execute("BEGIN")
    try:
        order_id = order_db.execute(
            "INSERT INTO orders(user_id, amount, status, kind) VALUES (?, ?, 'CREATED', 'outbox')",
            (user_id, amount)).lastrowid
        event = {"eventId": event_id, "orderId": order_id, "userId": user_id, "points": amount}
        order_db.execute("INSERT INTO outbox(event_id, topic, payload) VALUES (?, ?, ?)",
                         (event_id, TOPIC, json.dumps(event)))
        order_db.execute("COMMIT")        # 订单和消息：要么都在，要么都不在
    except Exception:
        order_db.execute("ROLLBACK")
        raise
    return {"orderId": order_id, "eventId": event_id, "message": "下单成功，消息已写入本地消息表，等待投递"}


async def relay_once() -> None:
    """投递一轮：把所有 NEW 的消息发到 Kafka，发成功再标记 SENT"""
    global relay_mode
    rows = order_db.execute("SELECT event_id, topic, payload FROM outbox WHERE status = 'NEW' "
                            "ORDER BY id LIMIT 100").fetchall()
    if not rows:
        return
    mode = relay_mode
    for row in rows:
        try:
            if mode == "fail":
                raise SendFailed("Kafka 不可用")
            # key 用订单号：同一个订单的消息进同一个分区，保证顺序
            await producer.send_and_wait(row["topic"], row["payload"].encode(),
                                         key=str(json.loads(row["payload"])["orderId"]).encode())
        except Exception:
            order_db.execute("UPDATE outbox SET retries = retries + 1 WHERE event_id = ?", (row["event_id"],))
            continue      # 留着 NEW，下一轮再试
        if mode == "duplicate":
            continue      # 模拟：消息发出去了，进程在标记 SENT 之前挂了。下一轮会再发一次
        order_db.execute("UPDATE outbox SET status = 'SENT' WHERE event_id = ?", (row["event_id"],))
    if mode == "duplicate":
        relay_mode = "ok"     # 只「挂」一次，重启后恢复正常


async def relay_loop() -> None:
    while True:
        try:
            await relay_once()
        except Exception as e:          # 投递任务不能因为一次异常就退出
            print("relay error:", e)
        await asyncio.sleep(RELAY_INTERVAL_SECONDS)


# ---------------------------------------------------------------------------
# 积分服务这一侧：消费消息，用 event_id 去重
# ---------------------------------------------------------------------------
def handle_order_created(event: dict) -> None:
    try:
        points_db.execute("BEGIN")
        points_db.execute("INSERT INTO consumed_message(message_id) VALUES (?)", (event["eventId"],))
        points_db.execute("INSERT INTO user_points(user_id, points) VALUES (?, ?) "
                          "ON CONFLICT(user_id) DO UPDATE SET points = points + excluded.points",
                          (event["userId"], event["points"]))
        points_db.execute("COMMIT")
    except sqlite3.IntegrityError:          # 重复消息：跳过，但照常提交位点
        points_db.execute("ROLLBACK")
        stats["duplicatesSkipped"] += 1


async def consume_loop() -> None:
    consumer = AIOKafkaConsumer(TOPIC, bootstrap_servers=KAFKA_BOOTSTRAP, group_id="py-points-service",
                                enable_auto_commit=False, auto_offset_reset="earliest")
    await consumer.start()
    try:
        async for msg in consumer:
            handle_order_created(json.loads(msg.value))
            await consumer.commit()         # 处理完再提交位点：宁可重复（有去重兜底），不可丢
    finally:
        await consumer.stop()


async def start_kafka() -> list[asyncio.Task]:
    global producer
    admin = AIOKafkaAdminClient(bootstrap_servers=KAFKA_BOOTSTRAP)
    await admin.start()
    try:
        await admin.create_topics([NewTopic(TOPIC, num_partitions=3, replication_factor=1)])
    except TopicAlreadyExistsError:
        pass
    finally:
        await admin.close()
    producer = AIOKafkaProducer(bootstrap_servers=KAFKA_BOOTSTRAP, acks="all", enable_idempotence=True)
    await producer.start()
    return [asyncio.create_task(relay_loop()), asyncio.create_task(consume_loop())]


def outbox_state() -> dict:
    counts = {r["status"]: r["n"] for r in order_db.execute("SELECT status, COUNT(*) n FROM outbox GROUP BY status")}
    return {
        "orders": one(order_db, "SELECT COUNT(*) FROM orders WHERE kind IN ('naive', 'outbox')"),
        "outboxNew": counts.get("NEW", 0),
        "outboxSent": counts.get("SENT", 0),
        "maxRetries": one(order_db, "SELECT COALESCE(MAX(retries), 0) FROM outbox"),
        "points": one(points_db, "SELECT COALESCE(SUM(points), 0) FROM user_points"),
        "consumedMessages": one(points_db, "SELECT COUNT(*) FROM consumed_message"),
        "duplicatesSkipped": stats["duplicatesSkipped"],
        "relayMode": relay_mode,
    }
