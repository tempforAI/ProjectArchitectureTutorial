"""
事件驱动范例（Python / FastAPI + aiokafka 版）。接口和 Java 版完全一致。

为了少写重复代码，订单、库存、积分、通知、统计五个服务放在同一个文件里，
启动时用环境变量 ROLE 决定「我是谁」。docker-compose 会用同一个镜像启动多个容器，
每个容器是一个独立的进程、独立的消费组，效果和五个独立项目一样。
"""
import asyncio
import json
import logging
import os
import time
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from aiokafka import AIOKafkaConsumer, AIOKafkaProducer
from aiokafka.admin import AIOKafkaAdminClient, NewTopic
from aiokafka.errors import TopicAlreadyExistsError
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

ROLE = os.getenv("ROLE", "order")              # order / inventory / points / notification / analytics
BOOTSTRAP = os.getenv("KAFKA_BOOTSTRAP", "localhost:9094")
TOPIC = "order-events"

logging.basicConfig(level=logging.INFO, format=f"%(asctime)s {ROLE}-service %(message)s")
log = logging.getLogger(ROLE)
logging.getLogger("aiokafka").setLevel(logging.WARNING)


# =====================================================================
# 订阅者：库存、积分、通知、统计。每个都是一个独立的「消费组」
# =====================================================================

class Subscriber:
    """
    所有订阅者的公共部分：解析消息、按 eventId 去重、计数。

    为什么要去重？Kafka 默认保证「至少投递一次」：消费者处理完、还没来得及提交进度就重启了，
    同一条消息会再收到一次。所以订阅者必须是「幂等」的：同一个事件处理两次，效果和一次一样。
    这里用内存里的 set 记住处理过的 eventId；真实项目要存进数据库（一张表加唯一索引）。
    """

    def __init__(self):
        self.seen: set[str] = set()
        self.processed = 0
        self.duplicates = 0

    async def on_message(self, value: bytes) -> None:
        e = json.loads(value)
        if e["eventId"] in self.seen:
            self.duplicates += 1
            log.info("重复的事件 %s（订单 %s），跳过", e["eventId"][:8], e["orderId"])
            return
        self.seen.add(e["eventId"])
        await self.apply(e)
        self.processed += 1

    async def apply(self, e: dict) -> None:
        raise NotImplementedError

    def state(self) -> dict:
        return {"service": ROLE, "processed": self.processed, "duplicatesSkipped": self.duplicates}


class InventorySubscriber(Subscriber):
    """库存服务：收到「订单已创建」，扣减库存"""

    def __init__(self):
        super().__init__()
        self.stock = {1: 100, 2: 50, 3: 20}

    async def apply(self, e):
        self.stock[e["productId"]] = self.stock.get(e["productId"], 0) - e["quantity"]
        log.info("扣库存：订单 %s 商品 %s -%s，剩余 %s", e["orderId"], e["productId"], e["quantity"],
                 self.stock[e["productId"]])

    def state(self):
        return {**super().state(), "stock": {str(k): v for k, v in sorted(self.stock.items())}}


class PointsSubscriber(Subscriber):
    """积分服务：收到「订单已创建」，按金额给用户加积分（每 10 元 1 分）"""

    def __init__(self):
        super().__init__()
        self.points: dict[int, int] = {}

    async def apply(self, e):
        add = int(e["amount"] // 10)
        self.points[e["userId"]] = self.points.get(e["userId"], 0) + add
        log.info("加积分：订单 %s 用户 %s +%s，现在 %s", e["orderId"], e["userId"], add, self.points[e["userId"]])

    def state(self):
        return {**super().state(), "points": {str(k): v for k, v in sorted(self.points.items())}}


class NotificationSubscriber(Subscriber):
    """通知服务：收到「订单已创建」，发短信。故意让每条慢 1 秒，证明它再慢也拖不慢下单接口"""

    def __init__(self):
        super().__init__()
        self.sent: list[str] = []

    async def apply(self, e):
        await asyncio.sleep(1)                     # 模拟短信平台很慢
        msg = f"【短信】用户 {e['userId']}：您的订单 {e['orderId']} 已创建"
        self.sent.append(msg)
        log.info(msg)

    def state(self):
        return {**super().state(), "lastSent": self.sent[-3:]}


class AnalyticsSubscriber(Subscriber):
    """
    统计服务：系统上线很久之后才「新加」的订阅者。它是一个全新的消费组，从最早的消息开始读，
    第一次启动就会把历史上所有订单事件补读一遍，订单服务一行代码都不用改。
    """

    def __init__(self):
        super().__init__()
        self.sales: dict[int, float] = {}

    async def apply(self, e):
        self.sales[e["productId"]] = self.sales.get(e["productId"], 0) + e["amount"]

    def state(self):
        return {**super().state(), "salesByProduct": {str(k): v for k, v in sorted(self.sales.items())}}


SUBSCRIBERS = {"inventory": InventorySubscriber, "points": PointsSubscriber,
               "notification": NotificationSubscriber, "analytics": AnalyticsSubscriber}

producer: AIOKafkaProducer | None = None
consumer: AIOKafkaConsumer | None = None
subscriber: Subscriber | None = None
paused = False


async def ensure_topic() -> None:
    """启动时创建主题 order-events（3 个分区；已经存在就什么也不做）"""
    admin = AIOKafkaAdminClient(bootstrap_servers=BOOTSTRAP)
    await admin.start()
    try:
        await admin.create_topics([NewTopic(TOPIC, num_partitions=3, replication_factor=1)])
    except TopicAlreadyExistsError:
        pass
    finally:
        await admin.close()


async def consume_loop() -> None:
    """不停地从 Kafka 拉消息、交给订阅者处理"""
    async for msg in consumer:
        try:
            await subscriber.on_message(msg.value)
        except Exception:
            log.exception("处理消息失败")     # 真实项目：重试几次，还不行就放进「死信队列」等人工处理


@asynccontextmanager
async def lifespan(_app: FastAPI):
    global producer, consumer, subscriber
    await ensure_topic()
    task = None
    if ROLE == "order":
        # acks="all"：等所有副本都写好才算发送成功，消息最不容易丢
        producer = AIOKafkaProducer(bootstrap_servers=BOOTSTRAP, acks="all")
        await producer.start()
    else:
        subscriber = SUBSCRIBERS[ROLE]()
        # group_id 是「消费组」：同一组里的多个实例分摊消息；不同的组各自完整地收到一份。
        # auto_offset_reset="earliest"：一个新的消费组第一次上线时，从最早的消息开始读
        consumer = AIOKafkaConsumer(TOPIC, bootstrap_servers=BOOTSTRAP, group_id=f"{ROLE}-service",
                                    auto_offset_reset="earliest")
        await consumer.start()
        task = asyncio.create_task(consume_loop())
    yield
    if producer:
        await producer.stop()
    if consumer:
        task.cancel()
        await consumer.stop()


app = FastAPI(title=f"{ROLE}-service", lifespan=lifespan)


# =====================================================================
# 订单服务：下单只做两件事，存订单，发一个 OrderCreated 事件
# =====================================================================

orders: dict[str, dict] = {}     # 演示用：存在内存里。真实项目存数据库，并用 Outbox 保证「存订单」和「发事件」一起成功


async def publish(event: dict) -> None:
    # key = orderId：同一个订单的事件进同一个分区，保证顺序。
    # send_and_wait 等 Kafka 确认写入成功（一般只要几毫秒），确认之后才告诉用户「下单成功」
    await producer.send_and_wait(TOPIC, json.dumps(event, ensure_ascii=False).encode(), key=event["orderId"].encode())





class PlaceOrder(BaseModel):
    userId: int
    productId: int
    quantity: int
    amount: float


@app.post("/orders", status_code=202)
async def place_order(req: PlaceOrder):
    if ROLE != "order":
        raise HTTPException(404, "我不是订单服务")
    start = time.perf_counter()
    order_id = "ORD-" + uuid.uuid4().hex[:8]
    # 事件用过去时命名：它描述一件「已经发生了的事实」，不是一个命令。
    # 订单服务只负责说「有人下单了」，谁关心、要做什么，它不知道，也不需要知道
    event = {"eventId": str(uuid.uuid4()), "eventType": "OrderCreated",
             "occurredAt": datetime.now(timezone.utc).isoformat(), "orderId": order_id,
             "userId": req.userId, "productId": req.productId, "quantity": req.quantity, "amount": req.amount}
    orders[order_id] = event
    await publish(event)
    cost_ms = round((time.perf_counter() - start) * 1000, 1)
    log.info("下单 %s，已发布 OrderCreated，耗时 %s ms", order_id, cost_ms)
    return {"orderId": order_id, "eventId": event["eventId"], "status": "CREATED", "costMs": cost_ms,
            "message": "订单已创建。库存、积分、通知会各自收到事件后处理，下单接口不等它们"}


@app.post("/admin/republish/{order_id}")
async def republish(order_id: str):
    """演示用：把某个订单的事件原样再发一次，模拟「同一条消息被投递两次」"""
    if order_id not in orders:
        raise HTTPException(404, "订单不存在")
    await publish(orders[order_id])
    return {"message": "同一个事件（eventId 不变）又发了一次", "eventId": orders[order_id]["eventId"]}


@app.get("/orders")
async def list_orders():
    return list(orders.values())


# =====================================================================
# 所有服务都有的管理接口
# =====================================================================

@app.get("/state")
async def state():
    if ROLE == "order":
        return {"service": "order", "orders": len(orders)}
    return {**subscriber.state(), "paused": paused}


@app.post("/admin/pause")
async def pause():
    """暂停消费，模拟这个服务下线了一段时间：新事件会在 Kafka 里排队"""
    global paused
    consumer.pause(*consumer.assignment())
    paused = True
    return {"message": f"{ROLE} 已暂停消费，新事件会在 Kafka 里排队"}


@app.post("/admin/resume")
async def resume():
    """恢复消费：从上次的位置接着处理，一条都不会少"""
    global paused
    consumer.resume(*consumer.assignment())
    paused = False
    return {"message": f"{ROLE} 已恢复消费，会从上次的位置接着处理"}
