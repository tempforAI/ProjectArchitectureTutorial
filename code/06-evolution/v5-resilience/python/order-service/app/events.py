"""
v3 新增：「订单已支付」事件，以及把它发到 Kafka 的生产者。

客户端用 confluent-kafka（底层是 C 写的 librdkafka，Kafka 官方生态里最成熟的 Python 客户端）。
它的生产者是线程安全的，整个进程共用一个即可。
"""
from __future__ import annotations

import json
import os
import threading

from confluent_kafka import KafkaException, Producer
from confluent_kafka.admin import AdminClient, NewTopic

KAFKA_SERVERS = os.getenv("KAFKA_SERVERS", "localhost:9092")
# Java 版和 Python 版共用一个 Kafka 时，用不同的主题和消费组名，互不干扰（docker-compose.yml 里设置）
TOPIC = os.getenv("TOPIC_ORDER_PAID", "order-paid")
TOPIC_SECKILL = os.getenv("TOPIC_SECKILL", "seckill-order")      # v5 新增：秒杀订单
GROUP_PREFIX = os.getenv("GROUP_PREFIX", "")

_producer: Producer | None = None
_lock = threading.Lock()


def event_of(order: dict) -> dict:
    """
    由订单生成事件。eventId 用「事件类型 + 订单号」拼出来，而不是随机生成：
    同一个订单不管发了几次这个事件（支付平台重复回调、手动重发），eventId 都一样，
    消费者靠它识别「这件事我做过了」。
    金额用字符串传，避免浮点数误差。
    """
    return {"eventId": f"ORDER_PAID:{order['id']}", "orderId": order["id"], "userId": order["userId"],
            "productId": order["productId"], "quantity": order["quantity"], "amount": str(order["amount"])}


def ensure_topic() -> None:
    """启动时自动建主题：3 个分区（最多 3 个消费者实例并行处理），本地只有 1 个 Kafka 节点所以 1 个副本"""
    admin = AdminClient({"bootstrap.servers": KAFKA_SERVERS})
    topics = [NewTopic(t, num_partitions=3, replication_factor=1) for t in (TOPIC, TOPIC_SECKILL)]
    for future in admin.create_topics(topics).values():
        try:
            future.result(timeout=10)
        except KafkaException as e:
            if "TOPIC_ALREADY_EXISTS" not in str(e):
                raise


def _get_producer() -> Producer:
    global _producer
    with _lock:
        if _producer is None:
            # acks=all：等所有副本都写好才算发送成功，最不容易丢消息
            _producer = Producer({"bootstrap.servers": KAFKA_SERVERS, "acks": "all"})
        return _producer


def publish(event: dict) -> None:
    """
    同步等待 Kafka 确认写入（最多 5 秒），一般只要几毫秒。
    用订单号做消息的 key：同一个订单的消息一定进同一个分区，保证先后顺序。
    发送失败会抛异常 → 支付回调返回 500 → 支付平台过一会儿重试 → 重试时会再发一次。
    也就是说，我们借用了支付平台的重试，保证「至少发出去一次」。
    """
    send(TOPIC, str(event["orderId"]), event)


def send(topic: str, key: str, value: dict) -> None:
    """发一条消息并等 Kafka 确认，失败抛异常"""
    result: dict = {}
    done = threading.Event()

    def on_delivery(err, _msg):
        result["err"] = err
        done.set()

    p = _get_producer()
    p.produce(topic, key=key, value=json.dumps(value, ensure_ascii=False), on_delivery=on_delivery)
    p.flush(5)          # 把缓冲区里的消息推出去，并触发上面的回调
    if not done.is_set():
        raise RuntimeError("发送 Kafka 消息超时")
    if result["err"] is not None:
        raise RuntimeError(f"发送 Kafka 消息失败：{result['err']}")
