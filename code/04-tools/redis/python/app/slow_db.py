"""
一个故意很慢的「数据库」。

真实项目里这里会是 MySQL / PostgreSQL。为了让范例一条命令就能跑起来，
并且让「缓存到底快了多少」一眼可见，这里用内存字典模拟，每次查询固定耗时 200 毫秒，
并统计被查询的总次数。
"""
from __future__ import annotations

import asyncio

QUERY_DELAY_SECONDS = 0.2


class SlowDatabase:
    def __init__(self) -> None:
        # 只有 id 1~20 的商品存在；查 id 999 之类的会返回 None，用来演示「缓存穿透」
        self._products = {
            i: {"id": i, "name": f"商品{i}", "price": round(9.9 * i, 2)} for i in range(1, 21)
        }
        self.query_count = 0

    async def find_product(self, pid: int) -> dict | None:
        self.query_count += 1
        await asyncio.sleep(QUERY_DELAY_SECONDS)
        product = self._products.get(pid)
        return dict(product) if product else None

    async def update_product(self, pid: int, name: str, price: float) -> bool:
        self.query_count += 1
        await asyncio.sleep(QUERY_DELAY_SECONDS)
        if pid not in self._products:
            return False
        self._products[pid].update(name=name, price=price)
        return True
