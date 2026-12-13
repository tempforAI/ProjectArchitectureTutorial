"""基础设施层：sqlite3 实现的仓储、建表、事务上下文。"""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from typing import Iterator

from .domain import Order, OrderLine, Product, Status

SCHEMA = """
DROP TABLE IF EXISTS order_line;
DROP TABLE IF EXISTS orders;
DROP TABLE IF EXISTS product;
CREATE TABLE product (
    sku TEXT PRIMARY KEY, name TEXT NOT NULL, price_cents INTEGER NOT NULL, stock INTEGER NOT NULL
);
CREATE TABLE orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT, status TEXT NOT NULL,
    total_cents INTEGER NOT NULL, source TEXT NOT NULL
);
CREATE TABLE order_line (
    order_id INTEGER NOT NULL, sku TEXT NOT NULL, name TEXT NOT NULL,
    unit_price_cents INTEGER NOT NULL, quantity INTEGER NOT NULL
);
INSERT INTO product VALUES ('PEN', '中性笔', 1500, 100);
INSERT INTO product VALUES ('BOOK', '设计模式', 4500, 10);
INSERT INTO product VALUES ('MUG', '马克杯', 3900, 1);
INSERT INTO product VALUES ('TV', '电视机', 499900, 50);
"""


def connect(db_path: str) -> sqlite3.Connection:
    # isolation_level=None：关掉 sqlite3 模块「自动帮你 BEGIN」的行为，
    # 事务何时开始、何时提交完全由下面的 transaction() 说了算，边界清清楚楚
    conn = sqlite3.connect(db_path, isolation_level=None, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path: str) -> None:
    conn = connect(db_path)
    try:
        conn.executescript(SCHEMA)
    finally:
        conn.close()


@contextmanager
def transaction(conn: sqlite3.Connection) -> Iterator[None]:
    """相当于 Spring 的 @Transactional：正常结束提交，抛异常回滚。"""
    conn.execute("BEGIN")
    try:
        yield
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    else:
        conn.execute("COMMIT")


class SqliteProductRepository:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    def find_by_sku(self, sku: str) -> Product | None:
        row = self.conn.execute(
            "SELECT sku, name, price_cents FROM product WHERE sku = ?", (sku,)
        ).fetchone()
        return Product(row["sku"], row["name"], row["price_cents"]) if row else None

    def deduct_stock(self, sku: str, quantity: int) -> bool:
        # 条件更新是原子的，不会扣成负数；先 SELECT 再 UPDATE 会有并发超卖
        cur = self.conn.execute(
            "UPDATE product SET stock = stock - ? WHERE sku = ? AND stock >= ?",
            (quantity, sku, quantity),
        )
        return cur.rowcount == 1


class SqliteOrderRepository:
    """只管对象和表之间的转换，不做业务判断，也不自己提交事务。"""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    def save(self, order: Order) -> None:
        cur = self.conn.execute(
            "INSERT INTO orders (status, total_cents, source) VALUES (?, ?, 'rich')",
            (order.status.value, order.total_cents),
        )
        order.id = cur.lastrowid
        self.conn.executemany(
            "INSERT INTO order_line VALUES (?, ?, ?, ?, ?)",
            [(order.id, l.sku, l.name, l.unit_price_cents, l.quantity) for l in order.lines],
        )

    def find_by_id(self, order_id: int) -> Order | None:
        row = self.conn.execute("SELECT status FROM orders WHERE id = ?", (order_id,)).fetchone()
        if row is None:
            return None
        lines = [
            OrderLine(r["sku"], r["name"], r["unit_price_cents"], r["quantity"])
            for r in self.conn.execute(
                "SELECT * FROM order_line WHERE order_id = ? ORDER BY sku", (order_id,)
            )
        ]
        return Order.restore(order_id, Status(row["status"]), lines)
