"""
v3 新增：三个 Kafka 消费者（积分、短信、物流），以及「幂等消费」的通用写法。

消费组是 Kafka 的关键概念：同一个组里的多个实例「分着」处理消息（负载均衡）；
不同的组「各自完整地」收到每一条消息（广播）。
所以积分、短信、物流各拿到一份，互不影响：物流接口挂了，积分和短信照常处理。
将来要加「发优惠券」「通知数据仓库」，再加一个消费组就行，支付回调一行都不用改。
"""
from __future__ import annotations

import json
import logging
import threading
import time
from collections import defaultdict

from confluent_kafka import Consumer
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from . import fulfillment
from .db import engine
from .events import GROUP_PREFIX, KAFKA_SERVERS, TOPIC
from .util import now

log = logging.getLogger("consumers")

MAX_RETRIES = 120          # 处理失败每隔 1 秒重试一次，最多 120 次（约 2 分钟），和 Java 版一致
_processed: dict[str, int] = defaultdict(int)
_skipped: dict[str, int] = defaultdict(int)
_stats_lock = threading.Lock()
_stop = threading.Event()


def run_once(consumer: str, event_id: str, write, external=None) -> bool:
    """
    Kafka 保证「至少投递一次」，不保证「只投递一次」：消费者处理完、还没来得及提交位置就重启了，
    这条消息会再来一次；支付平台重复回调，也会让同一个事件再发一次。
    所以每个消费者都要能识别「这件事我做过了」。

    做法分三步：
      1. 先查 consumed_event 表：(消费者名, 事件id) 已经有了，说明做过，直接跳过；
      2. 调外部接口（如果有），放在事务外面，不占数据库连接；
      3. 一个短事务：插入 (消费者名, 事件id) + 写业务数据。主键冲突说明另一个线程刚做完，跳过；
         出错整个回滚，消费记录也没了，下次重投时还会再处理。
    第 1 步和第 3 步之间有一个很小的窗口，两条重复消息同时到达时，外部接口可能被调两次。
    要做到绝对不重复，得靠外部接口自己支持「幂等号」（比如短信平台按 eventId 去重），见正文 6.3.5。
    返回 True 表示真的执行了，False 表示是重复消息、已跳过。
    """
    with engine.connect() as conn:
        done = conn.execute(text("SELECT 1 FROM consumed_event WHERE consumer = :c AND event_id = :e"),
                            {"c": consumer, "e": event_id}).first()
    if done:
        return _count(_skipped, consumer, False)
    result = external() if external else None
    try:
        with engine.begin() as conn:
            conn.execute(text("INSERT INTO consumed_event (consumer, event_id, created_at) VALUES (:c, :e, :t)"),
                         {"c": consumer, "e": event_id, "t": now()})
            write(conn, result)
    except IntegrityError:
        return _count(_skipped, consumer, False)
    return _count(_processed, consumer, True)


def _count(counter: dict, consumer: str, ret: bool) -> bool:
    with _stats_lock:
        counter[consumer] += 1
    return ret


# 下面三个函数也给「同步模式」直接调用（?mode=sync，用来对比响应时间），所以单独拿出来

def handle_points(ev: dict) -> bool:
    return run_once("points", ev["eventId"], lambda conn, _: fulfillment.add_points(conn, ev))


def handle_sms(ev: dict) -> bool:
    return run_once("sms", ev["eventId"], lambda conn, _: fulfillment.record_sms(conn, ev),
                    external=lambda: fulfillment.call_sms_platform(ev))


def handle_logistics(ev: dict) -> bool:
    return run_once("logistics", ev["eventId"], lambda conn, no: fulfillment.record_shipment(conn, ev, no),
                    external=lambda: fulfillment.call_logistics_company(ev))


HANDLERS = {"points": handle_points, "sms": handle_sms, "logistics": handle_logistics}


def _loop(name: str, handler) -> None:
    """一个消费组一个线程：拉消息 → 处理（失败就重试）→ 处理成功后才提交位置（offset）"""
    c = Consumer({"bootstrap.servers": KAFKA_SERVERS, "group.id": GROUP_PREFIX + name,
                  "auto.offset.reset": "earliest",   # 新的消费组从最早的消息开始读
                  "enable.auto.commit": False})      # 不自动提交：处理成功了我们自己提交
    c.subscribe([TOPIC])
    try:
        while not _stop.is_set():
            msg = c.poll(1.0)
            if msg is None:
                continue
            if msg.error():
                log.warning("[%s] Kafka 错误：%s", name, msg.error())
                continue
            ev = json.loads(msg.value())
            for attempt in range(1, MAX_RETRIES + 2):
                try:
                    handler(ev)
                    break
                except Exception as e:       # noqa: BLE001  演示代码：任何错误都重试
                    if attempt > MAX_RETRIES or _stop.is_set():
                        # 生产环境这里应该把消息转进「死信主题」，人工处理
                        log.error("[%s] 事件 %s 重试 %d 次仍失败，放弃：%s", name, ev["eventId"], MAX_RETRIES, e)
                        break
                    log.warning("[%s] 处理事件 %s 失败（第 %d 次），1 秒后重试：%s", name, ev["eventId"], attempt, e)
                    time.sleep(1)
            c.commit(message=msg, asynchronous=False)
    finally:
        c.close()


def start() -> None:
    for name, handler in HANDLERS.items():
        threading.Thread(target=_loop, args=(name, handler), name=f"consumer-{name}", daemon=True).start()


def stop() -> None:
    _stop.set()


def stats() -> dict:
    with _stats_lock:
        return {n: {"processed": _processed[n], "duplicatesSkipped": _skipped[n]} for n in sorted(HANDLERS)}
