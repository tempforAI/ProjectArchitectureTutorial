"""【订单】下单（Saga 编排）、查订单、标记已支付"""
from __future__ import annotations

import logging

from sqlalchemy import text

from . import clients
from .breaker import BreakerOpenError
from .clients import RemoteCallError
from .db import engine
from .errors import ApiError
from .util import iso, money, now

log = logging.getLogger("orders")
fail_after_deduct = False          # 演示用：扣完库存后故意出错


def place_order(user_id: int, product_id: int, quantity: int) -> dict:
    """
    下单。v1 到 v3 是一个数据库事务：扣库存 + 建订单，要么都成功要么都回滚。
    拆服务以后，库存在另一个服务的另一个库里，一个事务包不住了。我们用最朴素的 Saga（编排式）：
      1. 本地建单，状态 PENDING；
      2. 调库存服务扣减（以订单号幂等）；
      3a. 成功：订单改成 UNPAID（待支付）；
      3b. 库存不足：订单改成 CANCELLED；
      3c. 出错或超时：不知道到底扣没扣，调「释放」补偿（也是幂等的），订单改成 CANCELLED。
    """
    if not 1 <= quantity <= 5:
        raise ApiError(400, "每单购买数量需要在 1 到 5 之间")
    try:
        p = clients.get_product(product_id)
    except RemoteCallError as e:
        raise ApiError(503, str(e)) from e
    with engine.begin() as conn:                                                     # 第 1 步
        order_id = insert_pending(conn, user_id, p, quantity)

    try:
        clients.deduct_stock(order_id, product_id, quantity)                        # 第 2 步
    except BreakerOpenError as e:                                                    # v5：熔断，请求没发出去
        _cancel(order_id, str(e))                                                    # 对方什么都没做，不用补偿
        raise ApiError(503, f"{e}，订单已取消，请稍后再试") from e
    except ApiError as e:                                                            # 3b 库存不足
        _cancel(order_id, e.message)
        raise
    except RemoteCallError as e:                                                     # 3c 出错
        r = clients.release_stock(order_id, product_id, quantity)
        _cancel(order_id, str(e))
        log.warning("订单 %s 扣库存出错，已补偿：%s", order_id, r)
        raise ApiError(503, f"{e}，订单已取消") from e

    if fail_after_deduct:
        # 模拟「库存扣了，订单服务自己却出错了」（比如这时候数据库抖了一下）。必须把库存还回去
        r = clients.release_stock(order_id, product_id, quantity)
        _cancel(order_id, "订单服务内部错误")
        raise ApiError(500, f"模拟故障：扣完库存后订单服务出错，已调用库存服务补偿（{r}），订单已取消")

    mark_unpaid(order_id)                                                            # 3a
    return {"orderId": order_id, "status": "UNPAID", "amount": money(p["price"] * quantity)}


def insert_pending(conn, user_id: int, p: dict, quantity: int) -> int:
    return conn.execute(text(
        "INSERT INTO orders (user_id, product_id, product_name, quantity, amount, status, created_at) "
        "VALUES (:u, :p, :n, :q, :a, 'PENDING', :t)"),
        {"u": user_id, "p": p["id"], "n": p["name"], "q": quantity, "a": p["price"] * quantity, "t": now()}).lastrowid


def mark_unpaid(order_id: int) -> None:
    with engine.begin() as conn:
        conn.execute(text("UPDATE orders SET status = 'UNPAID' WHERE id = :i AND status = 'PENDING'"),
                     {"i": order_id})


def cancel(order_id: int, reason: str) -> None:
    _cancel(order_id, reason)


def _cancel(order_id: int, reason: str) -> None:
    with engine.begin() as conn:
        conn.execute(text("UPDATE orders SET status = 'CANCELLED', cancel_reason = :r "
                          "WHERE id = :i AND status = 'PENDING'"), {"r": reason, "i": order_id})


def find(conn, order_id: int) -> dict | None:
    r = conn.execute(text("SELECT * FROM orders WHERE id = :i"), {"i": order_id}).mappings().first()
    if r is None:
        return None
    return {"id": r["id"], "userId": r["user_id"], "productId": r["product_id"], "quantity": r["quantity"],
            "amount": money(r["amount"]), "status": r["status"], "cancelReason": r["cancel_reason"],
            "tradeNo": r["trade_no"], "createdAt": iso(r["created_at"]), "paidAt": iso(r["paid_at"])}


def mark_paid(conn, order_id: int, trade_no: str) -> bool:
    """UNPAID → PAID，幂等，和 v1 一样"""
    res = conn.execute(text("UPDATE orders SET status = 'PAID', trade_no = :n, paid_at = :t "
                            "WHERE id = :i AND status = 'UNPAID'"), {"n": trade_no, "t": now(), "i": order_id})
    return res.rowcount == 1
