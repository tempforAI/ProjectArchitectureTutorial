"""
5.6 分布式 ID 与分布式锁（Python 版）

  GET  /ids/snowflake?count=5    雪花算法发号（workerId 启动时从 ZooKeeper 顺序节点领）
  GET  /ids/segment?count=25     号段模式发号（leaf_alloc 表）
  POST /reset                    库存重置为 10，号段表清零
  POST /stock/buy?lock=none|redis|zk   秒杀扣库存：不加锁 / Redis 锁 / ZooKeeper 锁
  GET  /stock                    看库存和卖出数量
  POST /lock/expire-demo?safe=true|false&watchdog=true|false   演示锁过期、误删别人的锁、看门狗
"""
import os
import time

import redis
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from kazoo.client import KazooClient

from .ids import SegmentIdGenerator, Snowflake, decode
from .locks import RedisLock

r = redis.Redis(host=os.getenv("REDIS_HOST", "localhost"), port=int(os.getenv("REDIS_PORT", "6379")), decode_responses=True)
zk = KazooClient(hosts=os.getenv("ZK_HOSTS", "localhost:2181"))
zk.start(timeout=15)

# 雪花算法的 workerId：在 ZooKeeper 上建一个「临时顺序节点」，用 ZooKeeper 分配的序号当 workerId。
# 每个运行中的实例序号都不同；实例挂了，临时节点自动消失
worker_node = zk.create("/id-lock/py-workers/worker-", ephemeral=True, sequence=True, makepath=True)
WORKER_ID = int(worker_node.rsplit("-", 1)[1]) % 1024
snowflake = Snowflake(WORKER_ID)
segments = SegmentIdGenerator("order", step=10)

STOCK, SOLD = "py:stock", "py:sold"
STOCK_LOCK_KEY, DEMO_LOCK_KEY = "py:lock:stock", "py:lock:demo"
ZK_LOCK_PATH = "/id-lock/py-locks/stock"

app = FastAPI(title="5.6 分布式 ID 与分布式锁（Python）")


@app.get("/ids/snowflake")
def snowflake_ids(count: int = 5):
    return {"workerId": WORKER_ID, "workerIdFrom": f"ZooKeeper 临时顺序节点 {worker_node}",
            "ids": [decode(snowflake.next_id()) for _ in range(count)]}


@app.get("/ids/segment")
def segment_ids(count: int = 25):
    ids = [segments.next_id() for _ in range(count)]
    return {"ids": ids, "dbCalls": segments.db_calls}


@app.post("/reset")
def reset():
    r.set(STOCK, 10)
    r.set(SOLD, 0)
    r.delete(STOCK_LOCK_KEY, DEMO_LOCK_KEY)
    segments.reset()
    return {"stock": 10, "sold": 0}


@app.get("/stock")
def stock():
    return {"stock": int(r.get(STOCK) or 0), "sold": int(r.get(SOLD) or 0)}


def buy_once() -> bool:
    """「先读再写」的扣库存：读和写之间有业务耗时，不加锁时别人会读到同样的库存"""
    left = int(r.get(STOCK) or 0)
    time.sleep(0.05)                 # 模拟查用户、算价格、风控……
    if left <= 0:
        return False
    r.set(STOCK, left - 1)
    r.incr(SOLD)
    return True


def result(ok: bool):
    return {"ok": ok, "message": "抢购成功" if ok else "卖完了"}


@app.post("/stock/buy")
def buy(lock: str = "none"):
    if lock == "none":
        return result(buy_once())
    if lock == "redis":
        lk = RedisLock(r, STOCK_LOCK_KEY, ttl_ms=30000, watchdog=True)
        if not lk.try_lock(wait_ms=5000):
            return JSONResponse(status_code=409, content={"ok": False, "message": "没抢到锁，稍后再试"})
        try:
            return result(buy_once())
        finally:
            lk.unlock()
    if lock == "zk":
        # kazoo 的 Lock：在 ZK_LOCK_PATH 下建临时顺序节点，序号最小的拿到锁，其他的监听前一个节点
        lk = zk.Lock(ZK_LOCK_PATH, "python")
        if not lk.acquire(timeout=5):
            return JSONResponse(status_code=409, content={"ok": False, "message": "没抢到锁，稍后再试"})
        try:
            return result(buy_once())
        finally:
            lk.release()
    return JSONResponse(status_code=400, content={"message": "lock 只能是 none / redis / zk"})


@app.post("/lock/expire-demo")
def expire_demo(safe: bool = True, watchdog: bool = False):
    """
    时间线（毫秒）：A 加锁，过期时间 1000，但要干 1500；1200 时 B 来加锁；1500 时 A 释放；1600 时 C 来加锁。
    safe=false：A 用 DEL 释放；safe=true：A 用 Lua 脚本比对令牌再删。watchdog=true：A 的锁有看门狗续期。
    """
    r.delete(DEMO_LOCK_KEY)
    events, t0 = [], time.monotonic()

    def wait_until(ms: int) -> None:
        time.sleep(max(0.0, t0 + ms / 1000 - time.monotonic()))

    a = RedisLock(r, DEMO_LOCK_KEY, ttl_ms=1000, watchdog=watchdog)
    a.try_lock()
    events.append("   0 ms  A 加锁成功，过期时间 1000 ms，开始干活，要干 1500 ms"
                  + ("；看门狗每 333 ms 续期一次" if watchdog else ""))

    wait_until(1100)
    events.append("1100 ms  A 还在干活，" + ("锁还在：看门狗一直在续期" if r.exists(DEMO_LOCK_KEY)
                                         else "锁已经过期，被 Redis 自动删了"))

    wait_until(1200)
    b = RedisLock(r, DEMO_LOCK_KEY, ttl_ms=1000, watchdog=True)
    b_held = b.try_lock()
    events.append("1200 ms  B 加锁" + ("成功" if b_held else "失败，锁还在 A 手里"))

    wait_until(1500)
    if safe:
        released = a.unlock()
        events.append("1500 ms  A 干完活，用 Lua 脚本释放：" + ("锁是自己的，删除成功" if released
                                                        else "锁的值不是自己的令牌，不删"))
    else:
        a.unsafe_unlock()
        events.append("1500 ms  A 干完活，用 DEL 释放：" + ("删掉的其实是 B 的锁！" if b_held else "删除成功"))

    wait_until(1600)
    c = RedisLock(r, DEMO_LOCK_KEY, ttl_ms=1000, watchdog=True)
    c_held = c.try_lock()
    if c_held and b_held:
        events.append("1600 ms  C 加锁成功：B 和 C 同时以为自己拿着锁！")
    elif c_held:
        events.append("1600 ms  C 加锁成功（A 已经正常释放）")
    else:
        events.append("1600 ms  C 加锁失败，锁还在 B 手里")

    for lk, held in ((b, b_held), (c, c_held)):
        if held:
            lk.unlock()
    r.delete(DEMO_LOCK_KEY)
    return {"events": events, "twoHolders": b_held and c_held, "aLostLockWhileWorking": b_held}
