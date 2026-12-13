"""
v2 新增：商品信息缓存（Cache-Aside，旁路缓存）。

读：先查 Redis，命中就返回；没命中再查数据库，并把结果写回 Redis（带过期时间）。
写：先改数据库，再删缓存（见 catalog.update）。

缓存的是「商品信息」，不含库存。库存每卖一件就变，放在同一个缓存里会被不停地删掉重建，
命中率很低。库存单独放在 Redis 的另一个 key 里（redis_stock.py）。这就是 6.1 节把商品表和库存表分开的回报。

缓存三大问题的对策（详见第 4 章 4.1 节）：
  - 雪崩：过期时间 = 10 分钟 + 0~2 分钟随机数
  - 穿透：数据库里没有的商品，也缓存一个「空值」1 分钟
  - 击穿：4.1 节的代码演示了互斥锁，这里为了聚焦没有重复实现
"""
from __future__ import annotations

import json
import random
import threading
from decimal import Decimal

from . import catalog
from .db import db_load, engine
from .rds import r

TTL_SECONDS = 600
TTL_JITTER = 120
NULL_TTL_SECONDS = 60
NULL_MARKER = "__NULL__"

_db_queries = 0
_lock = threading.Lock()


def key(pid: int) -> str:
    return f"product:info:{pid}"


def _load_from_db(pid: int) -> dict | None:
    global _db_queries
    with _lock:
        _db_queries += 1
    db_load.heavy_query()           # 商品详情是「重查询」：模拟 30 毫秒、数据库同时最多 10 个
    with engine.connect() as conn:
        return catalog.find(conn, pid)


def get(pid: int, use_cache: bool = True) -> tuple[dict | None, str]:
    """返回 (商品信息, 数据来源)"""
    if not use_cache:                       # 压测对比用：?nocache=true 时绕过缓存，相当于 v1
        return _load_from_db(pid), "db"
    cached = r.get(key(pid))
    if cached == NULL_MARKER:
        return None, "cache(null)"
    if cached is not None:
        p = json.loads(cached)
        p["price"] = Decimal(p["price"])
        return p, "cache"
    p = _load_from_db(pid)
    if p is None:
        r.set(key(pid), NULL_MARKER, ex=NULL_TTL_SECONDS)                              # 防穿透
    else:
        ttl = TTL_SECONDS + random.randint(0, TTL_JITTER)                                # 防雪崩
        r.set(key(pid), json.dumps({**p, "price": str(p["price"])}, ensure_ascii=False), ex=ttl)
    return p, "db"


def evict(pid: int) -> None:
    r.delete(key(pid))


def db_queries() -> int:
    return _db_queries
