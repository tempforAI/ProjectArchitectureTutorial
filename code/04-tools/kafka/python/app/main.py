"""
Kafka 实战范例（Python / FastAPI 版）

对应正文：chapters/04-tools/02-kafka.md

场景：电商订单事件。订单服务把「已下单 / 已支付 / 已发货」事件发到 Kafka 的 order-events topic，
积分服务和通知服务各自订阅。演示：
1. 生产者：key = 订单号，同一订单的事件进同一个分区，保证顺序；acks=all + 幂等生产者
2. 消费者组：同组内分摊分区，不同组各自完整消费一遍
3. offset 提交与重复消费：处理完才提交；模拟「处理完没来得及提交就崩溃」导致的重复投递
4. 幂等消费：按 eventId 去重
5. 重试 + 死信 topic
"""
from __future__ import annotations

import itertools
import json
import os
import threading
import time
import uuid
from contextlib import asynccontextmanager

from confluent_kafka import KafkaException, Producer
from confluent_kafka.admin import AdminClient, NewTopic
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from .consumers import DeadLetterConsumer, NotifyConsumer, PointsConsumer, Stats

BOOTSTRAP = os.getenv("KAFKA_BOOTSTRAP", "localhost:9092")
# 两个版本（Java、Python）共用一个 Kafka 时，用前缀把各自的 topic 和消费组隔开，互不干扰
PREFIX = os.getenv("TOPIC_PREFIX", "py.")
TOPIC = PREFIX + "order-events"          # 主 topic
DLT_TOPIC = TOPIC + ".DLT"               # 死信 topic

stats = Stats()
producer = Producer({
    "bootstrap.servers": BOOTSTRAP,
    "acks": "all",                 # 所有同步副本都写成功才算发送成功，最不容易丢消息
    "enable.idempotence": True,    # 幂等生产者：网络抖动导致的重试不会在 Kafka 里写出重复消息
})
order_seq = itertools.count(int(time.time()) % 100000 * 100)
consumers: list = []


def create_topics() -> None:
    """启动时建 topic：3 个分区（最多 3 个消费者能并行），1 个副本（单节点演示环境只能是 1）"""
    admin = AdminClient({"bootstrap.servers": BOOTSTRAP})
    futures = admin.create_topics([NewTopic(TOPIC, num_partitions=3, replication_factor=1),
                                   NewTopic(DLT_TOPIC, num_partitions=1, replication_factor=1)])
    for name, f in futures.items():
        try:
            f.result()
            print(f"已创建 topic：{name}")
        except KafkaException as e:
            if "TOPIC_ALREADY_EXISTS" not in str(e):
                raise


@asynccontextmanager
async def lifespan(_: FastAPI):
    create_topics()
    consumers.extend([
        # 同一个消费组 points-service 里放 2 个消费者，Kafka 会把 3 个分区分给它们
        PointsConsumer("points-0", BOOTSTRAP, PREFIX + "points-service", TOPIC, DLT_TOPIC, producer, stats),
        PointsConsumer("points-1", BOOTSTRAP, PREFIX + "points-service", TOPIC, DLT_TOPIC, producer, stats),
        # 另一个消费组：通知服务
        NotifyConsumer("notify-0", BOOTSTRAP, PREFIX + "notify-service", TOPIC, stats),
        DeadLetterConsumer("dlt-0", BOOTSTRAP, PREFIX + "dlt-viewer", DLT_TOPIC, stats),
    ])
    for c in consumers:
        c.start()
    yield
    for c in consumers:
        c.running = False


app = FastAPI(title="Kafka 实战范例（Python）", lifespan=lifespan)


def send(order_id: str, user_id: int, type_: str, amount: int, demo: str | None = None) -> dict:
    event = {"eventId": str(uuid.uuid4()), "orderId": order_id, "userId": user_id, "type": type_,
             "amount": amount, "demo": demo, "ts": int(time.time() * 1000)}
    result: dict = {}
    done = threading.Event()

    def on_delivery(err, msg) -> None:   # Kafka 确认收到（或失败）时回调
        result["err"], result["msg"] = err, msg
        done.set()

    # key = 订单号：Kafka 按 key 的哈希值选分区，同一个订单的所有事件一定落在同一个分区，
    # 而一个分区内的消息是严格有序的，所以「下单 → 支付 → 发货」不会乱序
    producer.produce(TOPIC, key=order_id, value=json.dumps(event, ensure_ascii=False), on_delivery=on_delivery)
    producer.flush(10)   # 演示里同步等结果，方便把分区和 offset 返回给你看；高吞吐时不要每条都 flush
    if not done.is_set() or result["err"]:
        raise HTTPException(500, f"发送失败：{result.get('err')}")
    m = result["msg"]
    return {"eventId": event["eventId"], "orderId": order_id, "type": type_,
            "partition": m.partition(), "offset": m.offset()}


class CreateOrder(BaseModel):
    userId: int
    amount: int


class NewEvent(BaseModel):
    type: str
    userId: int
    amount: int
    demo: str | None = None


@app.post("/orders")
def create_order(req: CreateOrder) -> dict:
    """下单：生成订单号，发出 CREATED 事件"""
    return send(f"O{next(order_seq)}", req.userId, "CREATED", req.amount)


@app.post("/orders/{order_id}/events")
def add_event(order_id: str, req: NewEvent) -> dict:
    """给已有订单追加事件：PAID / SHIPPED；demo 字段用来触发「重复投递」「毒消息」演示"""
    return send(order_id, req.userId, req.type, req.amount, req.demo)


@app.post("/demo/burst")
def burst(orders: int = 6, userId: int = 9000) -> dict:
    """一口气造 n 个订单，每个订单依次发 CREATED、PAID、SHIPPED，并且不同订单的事件交错着发"""
    ids = [f"O{next(order_seq)}" for _ in range(orders)]
    partitions: dict[str, int] = {}
    for type_ in ("CREATED", "PAID", "SHIPPED"):
        for oid in ids:
            partitions[oid] = send(oid, userId, type_, 100)["partition"]
    return {"orders": partitions}


@app.get("/orders/{order_id}/timeline")
def timeline(order_id: str) -> dict:
    """某个订单的事件按什么顺序被消费、在哪个分区"""
    with stats.lock:
        return {"orderId": order_id, "partition": stats.order_partition.get(order_id, -1),
                "events": list(stats.timeline.get(order_id, []))}


@app.get("/users/{user_id}/points")
def user_points(user_id: int) -> dict:
    with stats.lock:
        return {"userId": user_id, "points": stats.points.get(user_id, 0)}


@app.get("/stats")
def get_stats() -> dict:
    return stats.snapshot()


@app.get("/dlt")
def dead_letters() -> list[dict]:
    with stats.lock:
        return list(stats.dead_letters)
