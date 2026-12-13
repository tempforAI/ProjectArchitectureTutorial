"""
出站适配器：内存版。三个仓储共用一个 InMemoryDatabase，它自己实现事务端口。
用途：开发初期没有数据库时先跑起来；单元测试里替代真数据库。
"""
from __future__ import annotations

import copy
import threading
from contextlib import contextmanager
from typing import Iterator

from shop.domain import Order, Product

PRODUCTS = [Product(1, "机械键盘", 299), Product(2, "无线鼠标", 99), Product(3, "显示器", 1299)]
STOCK = {1: 10, 2: 5, 3: 2}


class InMemoryDatabase:
    def __init__(self) -> None:
        self._lock = threading.RLock()       # 同一时刻只允许一个事务，避免超卖
        self.reset()

    def reset(self) -> None:
        with self._lock:
            self.products = {p.id: p for p in PRODUCTS}
            self.stock = dict(STOCK)
            self.orders: dict[int, Order] = {}
            self.next_order_id = 1

    @contextmanager
    def transaction(self) -> Iterator[None]:
        with self._lock:
            # 先拍快照；业务抛异常就恢复快照，模拟数据库回滚
            snapshot = (copy.copy(self.stock), copy.copy(self.orders), self.next_order_id)
            try:
                yield
            except BaseException:
                self.stock, self.orders, self.next_order_id = snapshot
                raise


class InMemoryProductRepository:
    def __init__(self, db: InMemoryDatabase):
        self._db = db

    def find_by_id(self, product_id: int) -> Product | None:
        return self._db.products.get(product_id)

    def find_all(self) -> list[Product]:
        return sorted(self._db.products.values(), key=lambda p: p.id)


class InMemoryStockRepository:
    def __init__(self, db: InMemoryDatabase):
        self._db = db

    def quantity_of(self, product_id: int) -> int:
        return self._db.stock.get(product_id, 0)

    def save(self, product_id: int, quantity: int) -> None:
        self._db.stock[product_id] = quantity


class InMemoryOrderRepository:
    def __init__(self, db: InMemoryDatabase):
        self._db = db

    def save(self, order: Order) -> Order:
        saved = order.with_id(self._db.next_order_id)
        self._db.next_order_id += 1
        self._db.orders[saved.id] = saved
        return saved

    def find_by_id(self, order_id: int) -> Order | None:
        return self._db.orders.get(order_id)
