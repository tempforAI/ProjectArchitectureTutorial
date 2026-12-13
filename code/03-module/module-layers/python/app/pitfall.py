"""反例：事务边界放在仓储层，每次扣库存各自提交。

单看每个方法都「有事务」，合起来却不是一个事务：
第一件扣成功并且已经提交，第二件库存不足抛异常，第一件回不来了。
Java 版的同类坑是 @Transactional 自调用失效，见 SelfInvocationOrderService。
"""
from __future__ import annotations

import sqlite3

from .domain import DomainError
from .infrastructure import transaction


class EagerCommitProductRepository:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    def deduct_stock(self, sku: str, quantity: int) -> bool:
        with transaction(self.conn):  # 每次调用自己开、自己提交
            cur = self.conn.execute(
                "UPDATE product SET stock = stock - ? WHERE sku = ? AND stock >= ?",
                (quantity, sku, quantity),
            )
            return cur.rowcount == 1


def deduct_all(conn: sqlite3.Connection, items: dict[str, int]) -> None:
    repo = EagerCommitProductRepository(conn)
    for sku, qty in items.items():
        if not repo.deduct_stock(sku, qty):
            raise DomainError("INSUFFICIENT_STOCK", f"{sku} 库存不足")
