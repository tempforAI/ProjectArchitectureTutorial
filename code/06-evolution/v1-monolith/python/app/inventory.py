"""【库存模块】查库存、扣库存"""
from __future__ import annotations

from sqlalchemy import text


def stock_of(conn, pid: int) -> int:
    s = conn.execute(text("SELECT stock FROM inventory WHERE product_id = :p"), {"p": pid}).scalar()
    return int(s or 0)


def deduct(conn, pid: int, quantity: int) -> bool:
    """
    扣库存。关键在 WHERE 里的 stock >= :q：「检查够不够」和「扣减」是同一条 UPDATE，
    数据库会给这一行加锁、按顺序执行，所以几十个人同时抢最后几件也不会扣成负数（不会超卖）。
    """
    res = conn.execute(text("UPDATE inventory SET stock = stock - :q WHERE product_id = :p AND stock >= :q"),
                       {"q": quantity, "p": pid})
    return res.rowcount == 1
