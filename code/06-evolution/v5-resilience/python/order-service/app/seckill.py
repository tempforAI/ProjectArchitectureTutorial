"""
v5 新增：秒杀。

普通下单是「同步扣库存 + 建单」，每单都要打到库存服务的数据库，同一行库存被几千个请求抢行锁，排长队。
秒杀换一种做法，把一个请求拆成两段：
  前半段（同步，几毫秒）：在 Redis 里用一段 Lua 脚本判断「还有没有、这个人抢过没有」，有就扣一个名额，
                         发一条消息到 Kafka，立刻告诉用户「抢到了，正在生成订单」。
  后半段（异步，按数据库能承受的速度）：消费者从 Kafka 里一条条取出来，调库存服务真正扣减，建订单。
一万个人来抢 50 件，只有 50 条消息会进 Kafka，数据库只感受到 50 次写入。这就是「削峰」。
"""
from __future__ import annotations

import json
import logging
import os
import threading
import time
from datetime import datetime

import redis
from confluent_kafka import Consumer
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from . import clients, events, orders
from .db import engine
from .errors import ApiError

log = logging.getLogger("seckill")
r = redis.Redis.from_url(os.getenv("REDIS_URL", "redis://localhost:6379/0"), decode_responses=True)

# 整段脚本在 Redis 里一次执行完，中间不会插进别的命令，所以「判断 + 扣减 + 记人」是原子的，不会超卖。
# 返回：1 抢到；0 抢光了；-1 这个人抢过了；-2 秒杀还没开始（没预热）
_grab = r.register_script("""
local stock = redis.call('GET', KEYS[1])
if not stock then return -2 end
if redis.call('SISMEMBER', KEYS[2], ARGV[1]) == 1 then return -1 end
if tonumber(stock) <= 0 then return 0 end
redis.call('DECR', KEYS[1])
redis.call('SADD', KEYS[2], ARGV[1])
return 1
""")

_stats = {"accepted": 0, "persisted": 0}
_stats_lock = threading.Lock()
_stop = threading.Event()


def _stock_key(pid: int) -> str:
    return f"seckill:{pid}:stock"


def _users_key(pid: int) -> str:
    return f"seckill:{pid}:users"


def _count(name: str) -> None:
    with _stats_lock:
        _stats[name] += 1


def warmup(product_id: int) -> dict:
    """秒杀开始前预热：从库存服务读出真实库存，作为 Redis 里的名额数"""
    stock = clients.stock_of(product_id)
    r.set(_stock_key(product_id), stock)
    r.delete(_users_key(product_id))
    return {"productId": product_id, "seckillStock": stock}


def grab(user_id: int, product_id: int) -> dict:
    """前半段：抢名额。全程只碰 Redis 和 Kafka，不碰数据库"""
    res = _grab(keys=[_stock_key(product_id), _users_key(product_id)], args=[user_id])
    if res == -2:
        raise ApiError(400, "秒杀还没开始")
    if res == -1:
        raise ApiError(409, "每人限购一件，你已经抢到过了")
    if res == 0:
        raise ApiError(409, "已抢光")
    request_id = r.incr("seckill:request-id")
    try:
        r.set(f"seckill:request:{request_id}", "QUEUED", ex=3600)
        events.send(events.TOPIC_SECKILL, str(request_id),
                    {"requestId": request_id, "userId": user_id, "productId": product_id})
    except Exception as e:       # noqa: BLE001
        # 消息没发出去：把名额还回 Redis，让这个人可以重试。否则这件商品就凭空少了一件
        r.incr(_stock_key(product_id))
        r.srem(_users_key(product_id), user_id)
        r.delete(f"seckill:request:{request_id}")
        raise ApiError(503, "系统繁忙，请重试") from e
    _count("accepted")
    return {"requestId": request_id, "status": "QUEUED", "message": "抢到了，正在生成订单"}


def _order_id_of(conn, request_id: int) -> int | None:
    return conn.execute(text("SELECT order_id FROM seckill_request WHERE request_id = :r"),
                        {"r": request_id}).scalar()


def persist(request_id: int, user_id: int, product_id: int) -> None:
    """
    后半段：消费者建订单。一条消息可能被投递多次，所以每一步都要幂等：
      1. seckill_request 表以请求号为主键，重复消息插不进来，直接拿到上次建的订单号；
      2. 库存服务的扣减以订单号幂等；
      3. 订单状态用 WHERE status = 'PENDING' 条件更新。
    任何一步因为远程调用失败抛异常，消费循环会每秒重试，重试时从中断的地方接着做。
    """
    with engine.connect() as conn:
        order_id = _order_id_of(conn, request_id)
    if order_id is None:
        p = clients.get_product(product_id)
        try:
            with engine.begin() as conn:
                order_id = orders.insert_pending(conn, user_id, p, 1)
                conn.execute(text("INSERT INTO seckill_request (request_id, order_id, created_at) "
                                  "VALUES (:r, :o, :t)"), {"r": request_id, "o": order_id, "t": datetime.now()})
        except IntegrityError:
            with engine.connect() as conn:       # 并发的重复消息，另一个已经建好了
                order_id = _order_id_of(conn, request_id)
    with engine.connect() as conn:
        o = orders.find(conn, order_id)
    if o["status"] != "PENDING":
        return                                   # 这条消息之前已经处理完了
    try:
        clients.deduct_stock(order_id, product_id, 1)
        orders.mark_unpaid(order_id)
        _count("persisted")
    except ApiError as e:
        # Redis 名额和数据库库存对不上（比如秒杀期间有人走普通下单买走了几件）。以数据库为准，取消这一单
        orders.cancel(order_id, f"秒杀落库时{e.message}")
        log.warning("秒杀请求 %s 落库失败：%s", request_id, e.message)


def status(request_id: int) -> dict:
    """用户拿着请求号来问「我的订单好了没」"""
    with engine.connect() as conn:
        order_id = _order_id_of(conn, request_id)
        if order_id is not None:
            o = orders.find(conn, order_id)
            return {"requestId": request_id, "status": "QUEUED" if o["status"] == "PENDING" else o["status"],
                    "orderId": order_id}
    if r.exists(f"seckill:request:{request_id}"):
        return {"requestId": request_id, "status": "QUEUED"}
    raise ApiError(404, "没有这个秒杀请求")


def _loop() -> None:
    """
    落库消费者。只有 1 个线程按顺序处理，数据库的压力是平稳的，不会被瞬间的几千个请求冲垮。
    消息堆在 Kafka 里排队，排得再长也不怕。处理成功才提交 offset，失败每秒重试。
    """
    c = Consumer({"bootstrap.servers": events.KAFKA_SERVERS, "group.id": events.GROUP_PREFIX + "seckill-persist",
                  "auto.offset.reset": "earliest", "enable.auto.commit": False})
    c.subscribe([events.TOPIC_SECKILL])
    try:
        while not _stop.is_set():
            msg = c.poll(1.0)
            if msg is None or msg.error():
                continue
            m = json.loads(msg.value())
            while not _stop.is_set():
                try:
                    persist(m["requestId"], m["userId"], m["productId"])
                    break
                except Exception as e:       # noqa: BLE001  远程调用失败、熔断：1 秒后重试
                    log.warning("秒杀请求 %s 落库失败，1 秒后重试：%s", m["requestId"], e)
                    time.sleep(1)
            c.commit(message=msg, asynchronous=False)
    finally:
        c.close()


def start() -> None:
    threading.Thread(target=_loop, name="seckill-persist", daemon=True).start()


def stop() -> None:
    _stop.set()


def stats() -> dict:
    with _stats_lock:
        return dict(_stats)
