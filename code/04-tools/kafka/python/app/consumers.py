"""
三个消费者（每个都跑在自己的后台线程里）：

1. 积分服务 points-service：一个消费组里放 2 个消费者，分摊 3 个分区。
   - 手动提交 offset：处理完才提交
   - 幂等消费：按 eventId 去重，重复投递的消息不会让积分加两遍
   - 重试 + 死信：失败重试 2 次（一共 3 次），还不行就转发到死信 topic，然后继续处理后面的消息
2. 通知服务 notify-service：另一个消费组，和积分服务互不影响，各自完整地收一遍所有消息。
3. 死信查看器 dlt-viewer：把死信 topic 的消息读进内存，供 GET /dlt 查看。

confluent-kafka 的 Consumer 不是线程安全的，所以「一个线程一个 Consumer」，这也是官方推荐的用法。
"""
from __future__ import annotations

import json
import threading
import time
from collections import defaultdict

from confluent_kafka import Consumer, KafkaError, Producer, TopicPartition


class Stats:
    """内存里的统计数据，只为了让演示效果「看得见」。真实项目里这些都应该在数据库里。"""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.points_received = 0        # 积分服务收到的消息条数（包括重复投递的）
        self.points_processed = 0       # 真正执行了业务的条数
        self.duplicates_skipped = 0     # 因为「处理过了」而跳过的条数
        self.failed_attempts = 0        # 处理失败的次数（含重试）
        self.points: dict[int, int] = defaultdict(int)            # 用户 id → 积分
        self.assignment: dict[str, set[int]] = defaultdict(set)   # 消费者 → 它处理过的分区
        self.notify_received = 0
        self.timeline: dict[str, list[str]] = defaultdict(list)   # 订单号 → 按消费顺序排列的事件类型
        self.order_partition: dict[str, int] = {}
        self.dead_letters: list[dict] = []

    def snapshot(self) -> dict:
        with self.lock:
            return {
                "pointsService": {
                    "received": self.points_received,
                    "processed": self.points_processed,
                    "duplicatesSkipped": self.duplicates_skipped,
                    "failedAttempts": self.failed_attempts,
                    "assignment": {k: sorted(v) for k, v in sorted(self.assignment.items())},
                },
                "notifyService": {"received": self.notify_received},
                "deadLetters": len(self.dead_letters),
            }


class PoisonMessageError(Exception):
    pass


class ConsumerThread(threading.Thread):
    """一个后台线程 + 一个 Kafka Consumer，不停地 poll 消息"""

    def __init__(self, name: str, bootstrap: str, group: str, topic: str, auto_commit: bool) -> None:
        super().__init__(name=name, daemon=True)
        self.topic = topic
        self.running = True
        self.consumer = Consumer({
            "bootstrap.servers": bootstrap,
            "group.id": group,
            "auto.offset.reset": "earliest",       # 新的消费组从最早的消息开始读
            "enable.auto.commit": auto_commit,     # 积分服务关掉自动提交，处理完再手动提交
        })

    def run(self) -> None:
        self.consumer.subscribe([self.topic])
        while self.running:
            msg = self.consumer.poll(0.5)
            if msg is None:
                continue
            if msg.error():
                if msg.error().code() != KafkaError._PARTITION_EOF:
                    print(f"[{self.name}] 消费出错：{msg.error()}")
                continue
            self.handle(msg)
        self.consumer.close()

    def handle(self, msg) -> None:
        raise NotImplementedError


class PointsConsumer(ConsumerThread):
    MAX_ATTEMPTS = 3          # 第 1 次 + 重试 2 次
    RETRY_INTERVAL = 0.5      # 每次重试间隔 500 毫秒

    # 已处理的事件 id。真实项目里放数据库（唯一索引）或 Redis（SET NX + 过期时间），
    # 而且要和「加积分」放在同一个事务里，否则两步之间崩溃还是会出问题。
    # 两个消费者线程共用这一份，所以放在类上，并用锁保护
    processed_event_ids: set[str] = set()
    simulated_crash: set[str] = set()     # 只用于演示：哪些事件已经故意重投过一次
    shared_lock = threading.Lock()

    def __init__(self, name: str, bootstrap: str, group: str, topic: str, dlt_topic: str,
                 producer: Producer, stats: Stats) -> None:
        super().__init__(name, bootstrap, group, topic, auto_commit=False)
        self.dlt_topic, self.producer, self.stats = dlt_topic, producer, stats

    def handle(self, msg) -> None:
        event = json.loads(msg.value())
        with self.stats.lock:
            self.stats.points_received += 1
            self.stats.assignment[self.name].add(msg.partition())

        # ---- 重试：在当前线程里原地重试，期间不去拉同一分区后面的消息，所以不会打乱顺序 ----
        last_error: Exception | None = None
        for attempt in range(1, self.MAX_ATTEMPTS + 1):
            try:
                redeliver = self.process(event)
                break
            except PoisonMessageError as e:
                last_error = e
                with self.stats.lock:
                    self.stats.failed_attempts += 1
                print(f"[{self.name}] 处理失败（第 {attempt} 次）：{e}")
                if attempt < self.MAX_ATTEMPTS:
                    time.sleep(self.RETRY_INTERVAL)
        else:
            # ---- 重试用完：转发到死信 topic，带上原因和原始位置，方便以后排查和重投 ----
            self.producer.produce(self.dlt_topic, key=msg.key(), value=msg.value(), headers={
                "dlt-exception-message": str(last_error),
                "dlt-original-topic": msg.topic(),
                "dlt-original-partition": str(msg.partition()),
                "dlt-original-offset": str(msg.offset()),
            })
            self.producer.flush(10)
            self.consumer.commit(message=msg, asynchronous=False)   # 提交 offset，继续处理后面的消息
            return

        if redeliver:
            # 模拟：业务已经做完，但提交 offset 之前进程崩溃 / 发生了再平衡。
            # 把读取位置退回到这条消息，下一次 poll 会再收到它，效果和重启后重新消费一模一样
            self.consumer.seek(TopicPartition(msg.topic(), msg.partition(), msg.offset()))
            return
        # 一切顺利，提交 offset：告诉 Kafka「这条以及之前的我都处理完了」
        self.consumer.commit(message=msg, asynchronous=False)

    def process(self, event: dict) -> bool:
        """执行业务。返回 True 表示要演示「重复投递」。"""
        demo = event.get("demo")
        if demo == "poison":
            raise PoisonMessageError(f"订单 {event['orderId']} 的数据有问题，无法计算积分")

        unsafe = demo == "redeliver-unsafe"
        with self.shared_lock:
            # ① 幂等检查：这条事件处理过了吗？处理过就直接跳过
            if not unsafe and event["eventId"] in self.processed_event_ids:
                with self.stats.lock:
                    self.stats.duplicates_skipped += 1
                return False
            # ② 执行业务：已支付的订单，按金额加积分
            with self.stats.lock:
                if event["type"] == "PAID":
                    self.stats.points[event["userId"]] += event["amount"]
                self.stats.points_processed += 1
            # ③ 记下「已处理」
            self.processed_event_ids.add(event["eventId"])
            first_time = event["eventId"] not in self.simulated_crash
            self.simulated_crash.add(event["eventId"])
        return bool(demo and demo.startswith("redeliver") and first_time)


class NotifyConsumer(ConsumerThread):
    def __init__(self, name: str, bootstrap: str, group: str, topic: str, stats: Stats) -> None:
        super().__init__(name, bootstrap, group, topic, auto_commit=True)
        self.stats = stats

    def handle(self, msg) -> None:
        event = json.loads(msg.value())
        with self.stats.lock:
            self.stats.notify_received += 1
            self.stats.timeline[event["orderId"]].append(event["type"])
            self.stats.order_partition[event["orderId"]] = msg.partition()


class DeadLetterConsumer(ConsumerThread):
    def __init__(self, name: str, bootstrap: str, group: str, topic: str, stats: Stats) -> None:
        super().__init__(name, bootstrap, group, topic, auto_commit=True)
        self.stats = stats

    def handle(self, msg) -> None:
        headers = {k: v.decode() for k, v in (msg.headers() or [])}
        with self.stats.lock:
            self.stats.dead_letters.append({
                "key": msg.key().decode() if msg.key() else None,
                "value": msg.value().decode(),
                "error": headers.get("dlt-exception-message"),
            })
