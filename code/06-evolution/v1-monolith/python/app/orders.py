"""【订单模块】下单、查订单、标记已支付"""
from __future__ import annotations

from sqlalchemy import text

from . import catalog, inventory
from .db import engine
from .errors import ApiError
from .util import iso, money, now


def place_order(user_id: int, product_id: int, quantity: int) -> dict:
    """
    下单 = 扣库存 + 生成一条「待支付」订单。
    两件事在同一个数据库事务里（engine.begin()）：要么都成功，要么都不发生。
    单体 + 单库最大的福利就是这个：一致性由数据库保证。v4 拆成微服务后，这个福利就没了。
    """
    if not 1 <= quantity <= 5:
        raise ApiError(400, "每单购买数量需要在 1 到 5 之间")
    with engine.begin() as conn:                      # 开启事务，代码块正常结束就提交，抛异常就回滚
        p = catalog.find(conn, product_id)
        if p is None:
            raise ApiError(404, "商品不存在")
        if not inventory.deduct(conn, product_id, quantity):
            raise ApiError(409, "库存不足")
        amount = p["price"] * quantity
        res = conn.execute(text("INSERT INTO orders (user_id, product_id, quantity, amount, status, created_at) "
                                "VALUES (:u, :p, :q, :a, 'UNPAID', :t)"),
                           {"u": user_id, "p": product_id, "q": quantity, "a": amount, "t": now()})
        return {"orderId": res.lastrowid, "status": "UNPAID", "amount": amount}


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
