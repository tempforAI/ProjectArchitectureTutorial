"""
出站适配器：SQLite 数据库版。sqlite3 只出现在这个文件里，业务核心看不见它。
换成 MySQL / PostgreSQL，只需要再写一个这样的适配器。
"""
from __future__ import annotations

import sqlite3
import threading
from contextlib import contextmanager
from typing import Iterator

from shop.domain import Order, OrderLine, Product


class SqliteDatabase:
    def __init__(self, path: str):
        self.conn = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self._lock = threading.RLock()
        self._depth = 0
        self.conn.executescript("""
            CREATE TABLE IF NOT EXISTS product (id INTEGER PRIMARY KEY, name TEXT, price INTEGER);
            CREATE TABLE IF NOT EXISTS stock (product_id INTEGER PRIMARY KEY, quantity INTEGER);
            CREATE TABLE IF NOT EXISTS orders (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id TEXT, amount INTEGER,
                                               discount INTEGER, total INTEGER, status TEXT);
            CREATE TABLE IF NOT EXISTS order_line (order_id INTEGER, product_id INTEGER, name TEXT, price INTEGER,
                                                   quantity INTEGER);
        """)
        if self.conn.execute("SELECT COUNT(*) FROM product").fetchone()[0] == 0:
            self.reset()      # 文件数据库：只有第一次启动时放初始数据，重启后数据还在

    def reset(self) -> None:
        with self.transaction():
            for table in ("order_line", "orders", "stock", "product"):
                self.conn.execute(f"DELETE FROM {table}")
            self.conn.execute("DELETE FROM sqlite_sequence WHERE name = 'orders'")   # 订单号从 1 重新开始
            self.conn.executemany("INSERT INTO product VALUES (?, ?, ?)",
                                  [(1, "机械键盘", 299), (2, "无线鼠标", 99), (3, "显示器", 1299)])
            self.conn.executemany("INSERT INTO stock VALUES (?, ?)", [(1, 10), (2, 5), (3, 2)])

    @contextmanager
    def transaction(self) -> Iterator[None]:
        with self._lock:
            outer = self._depth == 0
            if outer:
                self.conn.execute("BEGIN IMMEDIATE")      # 一开始就拿写锁，避免两个下单同时扣同一份库存
            self._depth += 1
            try:
                yield
            except BaseException:
                self._depth -= 1
                if outer:
                    self.conn.execute("ROLLBACK")
                raise
            self._depth -= 1
            if outer:
                self.conn.execute("COMMIT")

    def query(self, sql: str, *args) -> list[tuple]:
        with self._lock:
            return self.conn.execute(sql, args).fetchall()


class SqliteProductRepository:
    def __init__(self, db: SqliteDatabase):
        self._db = db

    def find_by_id(self, product_id: int) -> Product | None:
        rows = self._db.query("SELECT id, name, price FROM product WHERE id = ?", product_id)
        return Product(*rows[0]) if rows else None

    def find_all(self) -> list[Product]:
        return [Product(*r) for r in self._db.query("SELECT id, name, price FROM product ORDER BY id")]


class SqliteStockRepository:
    def __init__(self, db: SqliteDatabase):
        self._db = db

    def quantity_of(self, product_id: int) -> int:
        rows = self._db.query("SELECT quantity FROM stock WHERE product_id = ?", product_id)
        return rows[0][0] if rows else 0

    def save(self, product_id: int, quantity: int) -> None:
        self._db.query("UPDATE stock SET quantity = ? WHERE product_id = ?", quantity, product_id)


class SqliteOrderRepository:
    """领域对象和表结构之间的转换，全在这里"""

    def __init__(self, db: SqliteDatabase):
        self._db = db

    def save(self, order: Order) -> Order:
        with self._db.transaction():
            cur = self._db.conn.execute(
                "INSERT INTO orders (user_id, amount, discount, total, status) VALUES (?, ?, ?, ?, ?)",
                (order.user_id, order.amount, order.discount, order.total, order.status))
            order_id = cur.lastrowid
            self._db.conn.executemany("INSERT INTO order_line VALUES (?, ?, ?, ?, ?)",
                                      [(order_id, l.product_id, l.name, l.price, l.quantity) for l in order.lines])
        return order.with_id(order_id)

    def find_by_id(self, order_id: int) -> Order | None:
        rows = self._db.query("SELECT id, user_id, amount, discount, total, status FROM orders WHERE id = ?", order_id)
        if not rows:
            return None
        lines = tuple(OrderLine(*r) for r in self._db.query(
            "SELECT product_id, name, price, quantity FROM order_line WHERE order_id = ?", order_id))
        oid, user_id, amount, discount, total, status = rows[0]
        return Order(oid, user_id, lines, amount, discount, total, status)
