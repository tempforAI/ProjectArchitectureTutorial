"""
RabbitMQ 实战范例（Python / FastAPI + aio-pika 版）

对应正文：chapters/04-tools/03-rabbitmq-rocketmq.md

演示：
1. 三种交换机的路由：fanout（广播）、direct（精确匹配）、topic（通配符匹配）
2. 发布确认（publisher confirm）+ mandatory 退回：知道消息有没有被 broker 收下、有没有进队列
3. 消费者手动确认：成功 ack，失败 nack(requeue=False) → 死信交换机 → 死信队列
4. 延迟队列：队列 TTL + 死信交换机，实现「下单 5 秒没付款自动取消」（真实业务一般 15 到 30 分钟）
"""
from __future__ import annotations

import itertools
import json
import os
import time
from contextlib import asynccontextmanager

import aio_pika
from aio_pika import DeliveryMode, ExchangeType, Message
from aio_pika.abc import AbstractIncomingMessage
from aio_pika.exceptions import DeliveryError
from fastapi import FastAPI
from pydantic import BaseModel

RABBIT_URL = os.getenv("RABBIT_URL", "amqp://guest:guest@localhost:5672/")
# 两个版本（Java、Python）共用一个 RabbitMQ 时，用前缀把各自的交换机和队列隔开
P = os.getenv("NAME_PREFIX", "py.")
ORDER_TIMEOUT_MS = int(os.getenv("ORDER_TIMEOUT_MS", "5000"))

# ---- 名字 ----
FANOUT_EX, DIRECT_EX, TOPIC_EX = P + "order.fanout", P + "order.direct", P + "order.topic"
SMS, EMAIL, INVOICE = P + "q.sms", P + "q.email", P + "q.invoice"
PAID_ALL, CN_ALL, AUDIT = P + "q.paid-all", P + "q.cn-all", P + "q.audit"
ROUTING_QUEUES = [SMS, EMAIL, INVOICE, PAID_ALL, CN_ALL, AUDIT]
POINTS, DLX, DEAD = P + "q.points", P + "dlx", P + "q.dead"
DELAY_EX, DELAY_Q, TIMEOUT_EX, TIMEOUT_Q = P + "order.delay", P + "q.order-delay", P + "order.timeout", P + "q.order-timeout"

# ---- 内存里的「数据库」和演示统计 ----
received: dict[str, list[str]] = {}
orders: dict[str, str] = {}             # 订单号 → UNPAID / PAID / CANCELLED
order_created_at: dict[str, float] = {}
order_closed_after_ms: dict[str, int] = {}
points: dict[int, int] = {}
dead: list[dict] = []
seq = itertools.count(int(time.time()) % 100000 * 100)

state: dict = {}


async def declare_topology(ch: aio_pika.abc.AbstractChannel) -> None:
    """声明所有交换机、队列、绑定（已存在就跳过）。durable=True：RabbitMQ 重启后还在"""
    fanout = await ch.declare_exchange(FANOUT_EX, ExchangeType.FANOUT, durable=True)
    direct = await ch.declare_exchange(DIRECT_EX, ExchangeType.DIRECT, durable=True)
    topic = await ch.declare_exchange(TOPIC_EX, ExchangeType.TOPIC, durable=True)
    q = {name: await ch.declare_queue(name, durable=True) for name in ROUTING_QUEUES}
    # fanout：不看路由键，绑定的队列每个都收到一份
    await q[SMS].bind(fanout)
    await q[EMAIL].bind(fanout)
    # direct：路由键完全相等才投递
    await q[INVOICE].bind(direct, "invoice")
    # topic：* 匹配一个单词，# 匹配零个或多个单词（单词之间用 . 分隔）
    await q[PAID_ALL].bind(topic, "order.paid.*")
    await q[CN_ALL].bind(topic, "order.*.cn")
    await q[AUDIT].bind(topic, "order.#")

    # 积分队列：被拒绝的消息转到死信交换机，最后落进死信队列
    dlx = await ch.declare_exchange(DLX, ExchangeType.FANOUT, durable=True)
    dead_q = await ch.declare_queue(DEAD, durable=True)
    await dead_q.bind(dlx)
    points_q = await ch.declare_queue(POINTS, durable=True, arguments={"x-dead-letter-exchange": DLX})
    await points_q.bind(direct, "points")

    # 延迟队列：q.order-delay 没有消费者，消息在里面「等过期」，过期后被转到 order.timeout 交换机
    delay_ex = await ch.declare_exchange(DELAY_EX, ExchangeType.DIRECT, durable=True)
    timeout_ex = await ch.declare_exchange(TIMEOUT_EX, ExchangeType.DIRECT, durable=True)
    delay_q = await ch.declare_queue(DELAY_Q, durable=True, arguments={
        "x-message-ttl": ORDER_TIMEOUT_MS,           # 队列里每条消息最多存活这么久
        "x-dead-letter-exchange": TIMEOUT_EX,        # 过期后转发到这里
        "x-dead-letter-routing-key": "timeout",
    })
    await delay_q.bind(delay_ex, "order")
    timeout_q = await ch.declare_queue(TIMEOUT_Q, durable=True)
    await timeout_q.bind(timeout_ex, "timeout")

    state["queues"] = {**q, POINTS: points_q, DEAD: dead_q, TIMEOUT_Q: timeout_q}


# ---------------------------------------------------------------------------
# 消费者
# ---------------------------------------------------------------------------

def make_routing_consumer(queue: str):
    async def on_message(msg: AbstractIncomingMessage) -> None:
        async with msg.process():          # 处理完自动 ack；抛异常则 reject
            received.setdefault(queue, []).append(f"{msg.routing_key} | {msg.body.decode()}")
    return on_message


async def on_points(msg: AbstractIncomingMessage) -> None:
    """
    积分服务：手动确认。
    成功 → ack，RabbitMQ 才把消息从队列删掉；失败 → reject(requeue=False)，消息进死信队列。
    如果 requeue=True，一条永远处理不了的消息会被无限次重新投递，CPU 打满、日志刷屏。
    """
    try:
        e = json.loads(msg.body)
        if e.get("poison"):
            raise ValueError("积分规则不存在，无法处理")
        points[e["userId"]] = points.get(e["userId"], 0) + e["amount"]
        await msg.ack()
    except Exception as ex:
        print(f"积分处理失败，拒绝并转入死信：{ex}")
        await msg.reject(requeue=False)


async def on_dead(msg: AbstractIncomingMessage) -> None:
    """死信队列：x-death 消息头里记录了它从哪个队列、因为什么原因「死」的"""
    async with msg.process():
        x_death = (msg.headers or {}).get("x-death") or [{}]
        d = x_death[0]
        dead.append({"body": msg.body.decode(), "fromQueue": d.get("queue"),
                     "reason": d.get("reason")})   # rejected：被拒绝；expired：过期；maxlen：队列满


async def on_order_timeout(msg: AbstractIncomingMessage) -> None:
    """订单超时检查：消息在延迟队列里「等」了 TTL 那么久之后才到这里"""
    async with msg.process():
        order_id = msg.body.decode()
        # 只取消「还没付款」的订单。已经付款的什么都不做，这一步本身就是幂等的
        if orders.get(order_id) == "UNPAID":
            orders[order_id] = "CANCELLED"
            order_closed_after_ms[order_id] = int((time.time() - order_created_at[order_id]) * 1000)
            print(f"订单超时未支付，已取消并释放库存：{order_id}")


@asynccontextmanager
async def lifespan(_: FastAPI):
    conn = await aio_pika.connect_robust(RABBIT_URL)
    # publisher_confirms：发布确认；on_return_raises：路由不到任何队列的消息被退回时抛异常，而不是悄悄丢掉
    pub_ch = await conn.channel(publisher_confirms=True, on_return_raises=True)
    await declare_topology(pub_ch)
    consume_ch = await conn.channel()
    await consume_ch.set_qos(prefetch_count=10)   # 每个消费者最多同时拿 10 条没确认的消息
    for name in ROUTING_QUEUES:
        q = await consume_ch.get_queue(name)
        await q.consume(make_routing_consumer(name))
    await (await consume_ch.get_queue(POINTS)).consume(on_points)
    await (await consume_ch.get_queue(DEAD)).consume(on_dead)
    await (await consume_ch.get_queue(TIMEOUT_Q)).consume(on_order_timeout)
    state["pub"] = pub_ch
    yield
    await conn.close()


app = FastAPI(title="RabbitMQ 实战范例（Python）", lifespan=lifespan)


async def send(exchange: str, routing_key: str, body: str) -> dict:
    """
    发送一条持久化消息，并等待 broker 的发布确认。
    confirmed：broker 已经安全收下；routed：至少进了一个队列。两者不是一回事：
    路由键写错时 broker 照样会确认，但消息会被退回、没进任何队列。
    """
    ch = state["pub"]
    ex = await ch.get_exchange(exchange, ensure=False)
    msg = Message(body.encode(), delivery_mode=DeliveryMode.PERSISTENT)   # 持久化：写盘，broker 重启不丢
    try:
        await ex.publish(msg, routing_key=routing_key, mandatory=True)    # 等到 broker 确认才返回
        return {"exchange": exchange, "routingKey": routing_key, "confirmed": True, "routed": True}
    except DeliveryError:
        print(f"消息被退回：exchange={exchange} routingKey={routing_key} 原因=NO_ROUTE")
        return {"exchange": exchange, "routingKey": routing_key, "confirmed": True, "routed": False}


@app.post("/demo/routing")
async def routing() -> list[dict]:
    """一次发出 7 条消息到三种交换机，然后用 GET /received 看它们各自被路由到了哪些队列"""
    received.clear()
    sent = [await send(FANOUT_EX, "", "订单 O1 已支付，通知用户"),
            await send(DIRECT_EX, "invoice", "订单 O1 开发票"),
            await send(DIRECT_EX, "refund", "订单 O1 退款（没有队列绑定 refund，会被退回）")]
    for rk in ("order.paid.cn", "order.paid.us", "order.created.cn", "order.refund.jp"):
        sent.append(await send(TOPIC_EX, rk, f"topic 消息 {rk}"))
    return sent


@app.get("/received")
def get_received() -> dict:
    return {q: list(received.get(q, [])) for q in sorted(ROUTING_QUEUES)}


class PointsReq(BaseModel):
    userId: int
    amount: int
    poison: bool = False


@app.post("/points")
async def add_points(req: PointsReq) -> dict:
    """给积分队列发一条消息；poison = true 时消费者会处理失败"""
    r = await send(DIRECT_EX, "points", req.model_dump_json())
    return {"confirmed": r["confirmed"], "routed": r["routed"]}


@app.get("/points/{user_id}")
def get_points(user_id: int) -> dict:
    return {"userId": user_id, "points": points.get(user_id, 0)}


@app.get("/dead")
def get_dead() -> list[dict]:
    return list(dead)


@app.post("/orders")
async def create_order() -> dict:
    """下单：订单状态为 UNPAID，同时往延迟队列发一条「到点检查」的消息"""
    order_id = f"O{next(seq)}"
    orders[order_id] = "UNPAID"
    order_created_at[order_id] = time.time()
    await send(DELAY_EX, "order", order_id)
    return {"orderId": order_id, "status": "UNPAID"}


@app.post("/orders/{order_id}/pay")
def pay(order_id: str) -> dict:
    ok = orders.get(order_id) == "UNPAID"
    if ok:
        orders[order_id] = "PAID"
    return {"orderId": order_id, "paid": ok, "status": orders.get(order_id, "NOT_FOUND")}


@app.get("/orders/{order_id}")
def get_order(order_id: str) -> dict:
    return {"orderId": order_id, "status": orders.get(order_id, "NOT_FOUND"),
            "closedAfterMs": order_closed_after_ms.get(order_id)}
