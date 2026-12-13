"""
Redis 实战范例（Python / FastAPI 版）

对应正文：chapters/04-tools/01-redis.md

本程序演示 Redis 最常见的五种用法：
1. 缓存（Cache-Aside）以及缓存三大问题的解决：穿透、击穿、雪崩
2. 计数器 + 排行榜（String INCR + Sorted Set）
3. 秒杀扣库存（Lua 脚本保证原子性）
4. 分布式锁（SET NX PX + 唯一值 + Lua 安全释放）
5. 限流（固定窗口计数器）

为了让效果看得见，「数据库」用一个故意很慢（每次查询 200 毫秒）的内存字典模拟，
并记录它一共被查询了多少次。这样你能直接看到：加了缓存之后数据库少挨了多少次查询。
"""
from __future__ import annotations

import asyncio
import json
import os
import random
import time
import uuid

import redis.asyncio as redis
from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel

from .slow_db import SlowDatabase

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

app = FastAPI(title="Redis 实战范例（Python）")
r = redis.from_url(REDIS_URL, decode_responses=True)
db = SlowDatabase()

# ---------------------------------------------------------------------------
# 1. 缓存：Cache-Aside（旁路缓存）+ 防穿透 + 防击穿 + 防雪崩
# ---------------------------------------------------------------------------

CACHE_TTL_SECONDS = 600        # 正常数据缓存 10 分钟
CACHE_TTL_JITTER = 120         # 再随机加 0~120 秒，防止大量 key 同时过期（防雪崩）
NULL_TTL_SECONDS = 60          # 「不存在」的结果也缓存 1 分钟（防穿透）
NULL_MARKER = "__NULL__"       # 用一个特殊字符串表示「数据库里没有」
LOCK_TTL_MS = 3000             # 重建缓存的互斥锁最多持有 3 秒（防击穿）


def product_key(pid: int) -> str:
    return f"product:{pid}"


async def save_to_cache(key: str, product: dict | None) -> None:
    if product is None:
        await r.set(key, NULL_MARKER, ex=NULL_TTL_SECONDS)                       # 防穿透
    else:
        ttl = CACHE_TTL_SECONDS + random.randint(0, CACHE_TTL_JITTER)             # 防雪崩
        await r.set(key, json.dumps(product, ensure_ascii=False), ex=ttl)


async def get_product_with_cache(pid: int, mutex: bool = True) -> tuple[dict | None, str]:
    """返回 (商品数据, 数据来源)。数据来源用来在接口里展示「这次是从哪拿到的」。

    mutex=False 时关闭互斥锁，用来对比演示「缓存击穿」：缓存失效瞬间所有请求都会冲向数据库。
    """
    key = product_key(pid)

    # 第一步：先查缓存
    cached = await r.get(key)
    if cached == NULL_MARKER:
        return None, "cache(null)"           # 命中「空值缓存」：数据库里确实没有，直接返回
    if cached is not None:
        return json.loads(cached), "cache"   # 命中缓存，最快的路径

    if not mutex:  # 不加锁的「朴素」写法：每个没命中缓存的请求都去查数据库
        product = await db.find_product(pid)
        await save_to_cache(key, product)
        return product, "db"

    # 第二步：缓存没命中。只允许一个请求去查数据库，其余请求等它把缓存填好（防击穿）
    lock_key = f"lock:{key}"
    lock_value = str(uuid.uuid4())
    for _ in range(60):  # 最多等大约 3 秒
        got_lock = await r.set(lock_key, lock_value, nx=True, px=LOCK_TTL_MS)
        if got_lock:
            try:
                # 拿到锁之后再查一次缓存：可能在我们等锁的时候，别人已经把缓存填好了
                cached = await r.get(key)
                if cached is not None:
                    return (None, "cache(null)") if cached == NULL_MARKER else (json.loads(cached), "cache")

                product = await db.find_product(pid)  # 慢查询，200ms
                await save_to_cache(key, product)
                return product, "db"
            finally:
                await release_lock(lock_key, lock_value)
        # 没抢到锁：说明别人正在查数据库，稍等一下再看缓存
        await asyncio.sleep(0.05)
        cached = await r.get(key)
        if cached is not None:
            return (None, "cache(null)") if cached == NULL_MARKER else (json.loads(cached), "cache(waited)")

    # 等太久了（极少发生），降级为直接查数据库
    return await db.find_product(pid), "db(fallback)"


class ProductUpdate(BaseModel):
    name: str
    price: float


@app.get("/products/{pid}")
async def get_product(pid: int, mutex: bool = True):
    start = time.perf_counter()
    product, source = await get_product_with_cache(pid, mutex)
    cost_ms = round((time.perf_counter() - start) * 1000, 1)
    if product is None:
        raise HTTPException(404, detail={"message": "商品不存在", "source": source, "costMs": cost_ms})
    return {"data": product, "source": source, "costMs": cost_ms}


@app.put("/products/{pid}")
async def update_product(pid: int, body: ProductUpdate):
    """更新数据：先改数据库，再删缓存（而不是更新缓存）。原因见正文 4.1.5 节。"""
    ok = await db.update_product(pid, body.name, body.price)
    if not ok:
        raise HTTPException(404, "商品不存在")
    await r.delete(product_key(pid))
    return {"message": "已更新数据库并删除缓存，下次读取会从数据库加载最新数据"}


@app.delete("/products/{pid}/cache")
async def evict_product_cache(pid: int):
    """手动删缓存，方便演示「缓存失效那一刻」的击穿场景。"""
    await r.delete(product_key(pid))
    return {"message": f"已删除 product:{pid} 的缓存"}


@app.get("/stats")
async def stats():
    """数据库一共被查询了多少次。用来对比「有没有缓存」「有没有互斥锁」的差别。"""
    return {"dbQueryCount": db.query_count}


@app.post("/stats/reset")
async def reset_stats():
    db.query_count = 0
    return {"dbQueryCount": 0}


# ---------------------------------------------------------------------------
# 2. 计数器 + 排行榜
# ---------------------------------------------------------------------------

@app.post("/products/{pid}/view")
async def view_product(pid: int):
    # INCR 是原子操作：就算一万个人同时访问，也不会少算
    views = await r.incr(f"views:{pid}")
    # Sorted Set：成员是商品 id，分数是浏览量，Redis 自动按分数排序
    await r.zincrby("ranking:views", 1, str(pid))
    return {"productId": pid, "views": views}


@app.get("/ranking")
async def ranking(top: int = 5):
    rows = await r.zrevrange("ranking:views", 0, top - 1, withscores=True)
    return [{"rank": i + 1, "productId": int(pid), "views": int(score)} for i, (pid, score) in enumerate(rows)]


# ---------------------------------------------------------------------------
# 3. 秒杀扣库存：Lua 脚本让「检查 + 扣减 + 记录」变成一个不可分割的动作
# ---------------------------------------------------------------------------

SECKILL_LUA = """
-- KEYS[1] = 库存 key，KEYS[2] = 已购买用户集合 key，ARGV[1] = 用户 id
if redis.call('SISMEMBER', KEYS[2], ARGV[1]) == 1 then
    return -1   -- 这个用户已经买过了（一人限购一件）
end
local stock = tonumber(redis.call('GET', KEYS[1]) or '0')
if stock <= 0 then
    return 0    -- 卖完了
end
redis.call('DECR', KEYS[1])
redis.call('SADD', KEYS[2], ARGV[1])
return 1        -- 抢购成功
"""
seckill_script = r.register_script(SECKILL_LUA)


@app.post("/seckill/{pid}/init")
async def seckill_init(pid: int, stock: int = 10):
    await r.set(f"seckill:stock:{pid}", stock)
    await r.delete(f"seckill:buyers:{pid}")
    return {"productId": pid, "stock": stock}


@app.post("/seckill/{pid}")
async def seckill(pid: int, userId: str):
    result = await seckill_script(keys=[f"seckill:stock:{pid}", f"seckill:buyers:{pid}"], args=[userId])
    messages = {1: "抢购成功", 0: "已售罄", -1: "每人限购一件，你已经买过了"}
    left = await r.get(f"seckill:stock:{pid}")
    return {"result": int(result), "message": messages[int(result)], "stockLeft": int(left or 0)}


# ---------------------------------------------------------------------------
# 4. 分布式锁：防止同一个订单被重复支付
# ---------------------------------------------------------------------------

RELEASE_LOCK_LUA = """
-- 只有锁的值等于我自己的 id 时才删除，防止误删别人的锁
if redis.call('GET', KEYS[1]) == ARGV[1] then
    return redis.call('DEL', KEYS[1])
end
return 0
"""
release_script = r.register_script(RELEASE_LOCK_LUA)


async def release_lock(key: str, value: str) -> None:
    await release_script(keys=[key], args=[value])


@app.post("/orders/{order_id}/pay")
async def pay_order(order_id: str):
    lock_key = f"lock:order:{order_id}"
    my_id = str(uuid.uuid4())          # 每个请求一个唯一 id，解锁时用来确认「这把锁是我的」
    if not await r.set(lock_key, my_id, nx=True, px=10_000):
        raise HTTPException(409, "这个订单正在支付中，请勿重复提交")
    try:
        await asyncio.sleep(1)         # 模拟调用支付渠道，耗时 1 秒
        return {"orderId": order_id, "message": "支付成功"}
    finally:
        await release_lock(lock_key, my_id)


# ---------------------------------------------------------------------------
# 5. 限流：每个 IP 每 10 秒最多 5 次
# ---------------------------------------------------------------------------

RATE_LIMIT = 5
RATE_WINDOW_SECONDS = 10


@app.get("/limited")
async def limited(request: Request):
    ip = request.client.host if request.client else "unknown"
    window = int(time.time()) // RATE_WINDOW_SECONDS
    key = f"rate:{ip}:{window}"
    # 用 pipeline 一次发送两条命令：计数 +1，并给 key 设过期时间（窗口结束后自动清理）
    async with r.pipeline(transaction=True) as pipe:
        count, _ = await pipe.incr(key).expire(key, RATE_WINDOW_SECONDS).execute()
    if count > RATE_LIMIT:
        raise HTTPException(429, f"请求太频繁：每 {RATE_WINDOW_SECONDS} 秒最多 {RATE_LIMIT} 次")
    return {"message": "请求成功", "usedInThisWindow": count, "limit": RATE_LIMIT}
