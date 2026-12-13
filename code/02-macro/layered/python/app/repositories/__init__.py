"""
数据访问层：只负责「存」和「取」，不做任何业务判断。
真实项目里这一层是 SQLAlchemy 的模型和查询，背后是 MySQL / PostgreSQL 的表。
"""
from __future__ import annotations

import itertools
import threading
from contextlib import contextmanager

from app.domain import Order, OrderLine, Product


class ProductRepository:
    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self._table = {1: Product(1, "机械键盘", 299), 2: Product(2, "无线鼠标", 99), 3: Product(3, "显示器", 1299)}

    def find_by_id(self, pid: int) -> Product | None:
        print(f"  [repository] SELECT * FROM product WHERE id = {pid}")
        return self._table.get(pid)

    def find_all(self) -> list[Product]:
        return list(self._table.values())


class StockRepository:
    """库存表的数据访问。注意：「库存够不够」这种判断不写在这里，写在业务层"""

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self._table = {1: 10, 2: 5, 3: 2}

    def find_quantity(self, pid: int) -> int:
        return self._table.get(pid, 0)

    def update_quantity(self, pid: int, quantity: int) -> None:
        print(f"  [repository] UPDATE stock SET quantity = {quantity} WHERE product_id = {pid}")
        self._table[pid] = quantity


class OrderRepository:
    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self._table: dict[int, Order] = {}
        self._seq = itertools.count(1)

    def insert(self, user_id: str, lines: list[OrderLine], amount: int, discount: int) -> Order:
        """相当于 INSERT INTO orders ...，由数据库生成自增 id"""
        oid = next(self._seq)
        order = Order(oid, user_id, lines, amount, discount, amount - discount)
        print(f"  [repository] INSERT INTO orders (id, user_id, total) VALUES ({oid}, '{user_id}', {order.total})")
        self._table[oid] = order
        return order

    def find_by_id(self, oid: int) -> Order | None:
        return self._table.get(oid)


class TransactionRunner:
    """
    模拟数据库事务：串行执行，出异常就恢复库存、撤掉新订单。
    真实项目里这就是 SQLAlchemy 的 `with session.begin():`。事务是「数据访问」的技术细节，所以放在这一层。
    """

    def __init__(self, stock: StockRepository, orders: OrderRepository) -> None:
        self._stock, self._orders = stock, orders
        self._lock = threading.Lock()

    @contextmanager
    def transaction(self):
        with self._lock:
            stock_before = dict(self._stock._table)
            orders_before = set(self._orders._table)
            try:
                yield
            except Exception:
                print("  [repository] ROLLBACK")
                self._stock._table = stock_before
                self._orders._table = {k: v for k, v in self._orders._table.items() if k in orders_before}
                raise
