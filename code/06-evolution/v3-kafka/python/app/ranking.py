"""
v2 新增：热销排行榜。

用数据库做：每次 SELECT product_id, SUM(quantity) ... GROUP BY ... ORDER BY ... LIMIT 5，订单越多越慢。
用 Redis 的 Sorted Set（有序集合）：每卖出一件 ZINCRBY 加分，取前几名 ZREVRANGE，毫秒级。
"""
from __future__ import annotations

from . import product_cache
from .rds import r

KEY = "rank:sales"


def record_sale(pid: int, quantity: int) -> None:
    """支付成功后调用：这个商品的销量 + quantity"""
    r.zincrby(KEY, quantity, str(pid))


def top(n: int = 5) -> list[dict]:
    out = []
    for i, (pid, score) in enumerate(r.zrevrange(KEY, 0, n - 1, withscores=True), start=1):
        p, _ = product_cache.get(int(pid))            # 商品名也走缓存，排行榜不碰数据库
        out.append({"rank": i, "productId": int(pid), "name": p["name"] if p else "?", "sold": int(score)})
    return out
