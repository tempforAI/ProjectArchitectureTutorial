"""【订单模块】下单、查订单、标记已支付"""
from __future__ import annotations

from sqlalchemy import text

from . import catalog, inventory, redis_stock
from .db import engine
from .errors import ApiError
from .util import iso, money, now


def place_order(user_id: int, product_id: int, quantity: int) -> dict:
    """
    下单。v2 在 v1 的事务前面加了一道「Redis 预扣」：
      1. Redis 里预扣库存（Lua 脚本，原子操作），扣不到直接返回「库存不足」，不碰数据库；
      2. 扣到了，再进数据库事务：真正扣库存（带条件的 UPDATE，双保险）+ 建订单；
      3. 数据库这一步失败了，把 Redis 里预扣的加回去（补偿）。
    事务只包住第 2 步。Redis 不参与数据库事务，所以需要第 3 步手动补偿。
    """
    if not 1 <= quantity <= 5:
        raise ApiError(400, "每单购买数量需要在 1 到 5 之间")
    with engine.connect() as conn:
        p = catalog.find(conn, product_id)
    if p is None:
        raise ApiError(404, "商品不存在")
    if not redis_stock.try_deduct(product_id, quantity):
        raise ApiError(409, "库存不足")
    try:
        with engine.begin() as conn:                  # 开启事务，正常结束就提交，抛异常就回滚
            if not inventory.deduct(conn, product_id, quantity):     # 数据库仍然是最终的「账本」
                raise ApiError(409, "库存不足")
            amount = p["price"] * quantity
            res = conn.execute(text("INSERT INTO orders (user_id, product_id, quantity, amount, status, created_at) "
                                    "VALUES (:u, :p, :q, :a, 'UNPAID', :t)"),
                               {"u": user_id, "p": product_id, "q": quantity, "a": amount, "t": now()})
            return {"orderId": res.lastrowid, "status": "UNPAID", "amount": amount}
    except Exception:
        redis_stock.release(product_id, quantity)    # 补偿：数据库没扣成，Redis 也要还回去
        raise


def find(conn, order_id: int) -> dict | None:
    r = conn.execute(text("SELECT * FROM orders WHERE id = :i"), {"i": order_id}).mappings().first()
    if r is None:
        return None
    return {"id": r["id"], "userId": r["user_id"], "productId": r["product_id"], "quantity": r["quantity"],
            "amount": money(r["amount"]), "status": r["status"], "tradeNo": r["trade_no"],
            "createdAt": iso(r["created_at"]), "paidAt": iso(r["paid_at"])}


def mark_paid(conn, order_id: int, trade_no: str) -> bool:
    """
    UNPAID → PAID。WHERE status = 'UNPAID' 是幂等的关键：同一订单的回调来两次，
    第二次 UPDATE 影响 0 行，我们就知道「已经处理过了」。
    """
    res = conn.execute(text("UPDATE orders SET status = 'PAID', trade_no = :n, paid_at = :t "
                            "WHERE id = :i AND status = 'UNPAID'"), {"n": trade_no, "t": now(), "i": order_id})
    return res.rowcount == 1
