"""
v2 新增：库存预扣。

下单时先在 Redis 里扣库存（几十微秒），扣成功的请求才去数据库真正扣减和建订单；
扣失败（卖完了）的请求直接返回「库存不足」，根本不碰数据库。

数据库仍然是「账本」，Redis 只是「门卫」：
  - 最终扣库存还是数据库那条带条件的 UPDATE（inventory.deduct），双保险，不会超卖；
  - 数据库那一步失败了，要把 Redis 扣掉的加回来（release）；
  - 两边万一不一致（比如进程在中间崩了），由定时对账任务以数据库为准修正。
"""
from __future__ import annotations

import threading

from sqlalchemy import text

from . import inventory
from .db import engine
from .rds import r

# 「检查够不够 + 扣减」必须是一个整体，写成 Lua 脚本，Redis 执行它时不会插入别的命令。
# 返回 1 = 扣成功，0 = 库存不够，-1 = Redis 里还没有这个商品的库存
_deduct = r.register_script("""
local s = redis.call('GET', KEYS[1])
if not s then return -1 end
if tonumber(s) < tonumber(ARGV[1]) then return 0 end
redis.call('DECRBY', KEYS[1], ARGV[1])
return 1
""")

_rejected = 0
_lock = threading.Lock()


def key(pid: int) -> str:
    return f"stock:{pid}"


def _db_stock(pid: int) -> int:
    with engine.connect() as conn:
        return inventory.stock_of(conn, pid)


def load_if_absent(pid: int) -> None:
    r.set(key(pid), _db_stock(pid), nx=True)          # 只在 Redis 里还没有时写入（SETNX）


def warmup() -> None:
    """
    启动预热：以数据库为准，把每个商品的库存写进 Redis。
    演示用的简化做法：示例默认的数据库每次重启可能被重置，所以让 Redis 跟着重置。
    生产环境多实例时不能这样做（一个实例重启会覆盖其他实例正在扣的库存），
    应该由单独的初始化任务在商品上架、活动开始前写入，并用定时对账任务核对。
    """
    with engine.connect() as conn:
        for pid, stock in conn.execute(text("SELECT product_id, stock FROM inventory")).all():
            r.set(key(pid), stock)


def try_deduct(pid: int, quantity: int) -> bool:
    global _rejected
    res = _deduct(keys=[key(pid)], args=[quantity])
    if res == -1:
        load_if_absent(pid)
        res = _deduct(keys=[key(pid)], args=[quantity])
    if res != 1:
        with _lock:
            _rejected += 1
    return res == 1


def release(pid: int, quantity: int) -> None:
    """补偿：数据库那一步失败了，把 Redis 里预扣的库存加回去"""
    r.incrby(key(pid), quantity)


def stock_of(pid: int) -> int:
    s = r.get(key(pid))
    if s is None:
        load_if_absent(pid)
        s = r.get(key(pid))
    return int(s or 0)


def rejected_count() -> int:
    return _rejected
