"""
方案二：Saga（编排式）

下单要依次调用四个服务：订单服务建单 → 库存服务扣库存 → 账户服务扣款 → 物流服务建运单，最后确认订单。
每一步都是各自数据库里的本地事务，提交了就是提交了。某一步失败，就**倒着**执行前面每一步的补偿动作：
退款、回补库存、取消订单。

几条规矩（正文 5.4 详细讲）：
1. 每一步、每个补偿都要幂等：用 saga_id 当幂等键，写流水表（5.3 的做法）。
2. 失败的那一步也要补偿：调用超时时，你不知道对方到底做没做。没做的，补偿时发现没有流水，就是「空补偿」，直接返回成功。
3. 每一步都写 saga_log：编排器挂了，重启后能从日志知道走到哪一步、该继续还是该补偿。
4. 补偿不能失败：失败就重试，重试多次还不行就报警，人工处理。
"""
from __future__ import annotations

import sqlite3
import uuid

from .db import account_db, inventory_db, order_db, one


class StepFailed(Exception):
    pass


class Ctx:
    def __init__(self, saga_id: str, user_id: int, product_id: int, quantity: int, amount: int, fail_at: str):
        self.saga_id, self.user_id, self.product_id = saga_id, user_id, product_id
        self.quantity, self.amount, self.fail_at = quantity, amount, fail_at


# ---------------------------------------------------------------------------
# 订单服务：建单 / 取消订单
# ---------------------------------------------------------------------------
def create_order(c: Ctx) -> str:
    oid = order_db.execute("INSERT INTO orders(user_id, amount, status, kind, saga_id) "
                           "VALUES (?, ?, 'PENDING', 'saga', ?)", (c.user_id, c.amount, c.saga_id)).lastrowid
    return f"订单 {oid} 待确认"


def cancel_order(c: Ctx) -> str:
    n = order_db.execute("UPDATE orders SET status = 'CANCELLED' WHERE saga_id = ? AND status = 'PENDING'",
                         (c.saga_id,)).rowcount
    return "订单已取消" if n else "空补偿：没有待确认的订单"


# ---------------------------------------------------------------------------
# 库存服务：扣库存 / 回补库存（流水表 + 本地事务，保证幂等）
# ---------------------------------------------------------------------------
def deduct_stock(c: Ctx) -> str:
    if c.fail_at == "inventory":
        raise StepFailed("库存服务不可用")
    inventory_db.execute("BEGIN")
    try:
        inventory_db.execute("INSERT INTO stock_log VALUES (?, 'DEDUCT', ?, ?)", (c.saga_id, c.product_id, c.quantity))
        n = inventory_db.execute("UPDATE stock SET available = available - ? WHERE product_id = ? AND available >= ?",
                                 (c.quantity, c.product_id, c.quantity)).rowcount
        if n == 0:
            inventory_db.execute("ROLLBACK")
            raise StepFailed("库存不足")
        inventory_db.execute("COMMIT")
    except sqlite3.IntegrityError:          # 重复调用：已经扣过了，幂等返回
        inventory_db.execute("ROLLBACK")
        return "已经扣过了（幂等）"
    return f"库存 -{c.quantity}"


def return_stock(c: Ctx) -> str:
    deducted = one(inventory_db, "SELECT quantity FROM stock_log WHERE saga_id = ? AND type = 'DEDUCT'", c.saga_id)
    if deducted is None:
        return "空补偿：没有扣减记录"          # 扣库存那一步根本没做成
    inventory_db.execute("BEGIN")
    try:
        inventory_db.execute("INSERT INTO stock_log VALUES (?, 'RETURN', ?, ?)", (c.saga_id, c.product_id, deducted))
        inventory_db.execute("UPDATE stock SET available = available + ? WHERE product_id = ?", (deducted, c.product_id))
        inventory_db.execute("COMMIT")
    except sqlite3.IntegrityError:          # 补偿被重复调用：已经回补过了
        inventory_db.execute("ROLLBACK")
        return "已经回补过了（幂等）"
    return f"库存 +{deducted}"


# ---------------------------------------------------------------------------
# 账户服务：扣款 / 退款
# ---------------------------------------------------------------------------
def pay(c: Ctx) -> str:
    if c.fail_at == "payment":
        raise StepFailed("账户服务不可用")
    account_db.execute("BEGIN")
    try:
        account_db.execute("INSERT INTO account_log VALUES (?, 'PAY', ?, ?)", (c.saga_id, c.user_id, c.amount))
        n = account_db.execute("UPDATE account SET balance = balance - ? WHERE user_id = ? AND balance >= ?",
                               (c.amount, c.user_id, c.amount)).rowcount
        if n == 0:
            account_db.execute("ROLLBACK")
            raise StepFailed("余额不足")
        account_db.execute("COMMIT")
    except sqlite3.IntegrityError:
        account_db.execute("ROLLBACK")
        return "已经扣过了（幂等）"
    if c.fail_at == "payment_timeout":
        # 钱已经扣了，但响应在路上丢了。编排器只看到「超时」
        raise StepFailed("调用超时（其实已经扣款成功）")
    return f"余额 -{c.amount}"


def refund(c: Ctx) -> str:
    paid = one(account_db, "SELECT amount FROM account_log WHERE saga_id = ? AND type = 'PAY'", c.saga_id)
    if paid is None:
        return "空补偿：没有扣款记录"
    account_db.execute("BEGIN")
    try:
        account_db.execute("INSERT INTO account_log VALUES (?, 'REFUND', ?, ?)", (c.saga_id, c.user_id, paid))
        account_db.execute("UPDATE account SET balance = balance + ? WHERE user_id = ?", (paid, c.user_id))
        account_db.execute("COMMIT")
    except sqlite3.IntegrityError:
        account_db.execute("ROLLBACK")
        return "已经退过了（幂等）"
    return f"余额 +{paid}"


# ---------------------------------------------------------------------------
# 物流服务：建运单（演示里没有自己的库，失败时也没什么可补偿的）
# ---------------------------------------------------------------------------
def create_shipment(c: Ctx) -> str:
    if c.fail_at == "shipping":
        raise StepFailed("收货地址不在配送范围")
    return "运单已创建"


def cancel_shipment(c: Ctx) -> str:
    return "空补偿：运单没有创建"


# 编排表：步骤名、执行动作、补偿动作。编排器按顺序执行，失败时倒序补偿
STEPS = [
    ("创建订单", create_order, cancel_order),
    ("扣库存", deduct_stock, return_stock),
    ("扣款", pay, refund),
    ("创建运单", create_shipment, cancel_shipment),
]


def log(c: Ctx, step: str, action: str, result: str, detail: str) -> str:
    order_db.execute("INSERT INTO saga_log(saga_id, step, action, result, detail) VALUES (?, ?, ?, ?, ?)",
                     (c.saga_id, step, action, result, detail))
    return f"{'执行' if action == 'EXECUTE' else '补偿'} {step}：{result}，{detail}"


def run_saga(user_id: int, product_id: int, quantity: int, amount: int, fail_at: str) -> dict:
    c = Ctx(uuid.uuid4().hex, user_id, product_id, quantity, amount, fail_at)
    trace: list[str] = []
    done: list[tuple] = []          # 已经「尝试过」的步骤（含失败的那一步），补偿时倒着来
    for name, execute, compensate in STEPS:
        done.append((name, compensate))
        try:
            trace.append(log(c, name, "EXECUTE", "OK", execute(c)))
        except StepFailed as e:
            trace.append(log(c, name, "EXECUTE", "FAILED", str(e)))
            for cname, comp in reversed(done):
                # 真实系统里，补偿失败要重试（指数退避），多次失败报警转人工；这里的补偿不会失败
                trace.append(log(c, cname, "COMPENSATE", "OK", comp(c)))
            return {"sagaId": c.saga_id, "status": "COMPENSATED", "trace": trace}
    order_db.execute("UPDATE orders SET status = 'CONFIRMED' WHERE saga_id = ?", (c.saga_id,))
    trace.append("全部成功：订单已确认")
    return {"sagaId": c.saga_id, "status": "COMPLETED", "trace": trace}


def saga_state() -> dict:
    statuses = {r["status"]: r["n"] for r in
                order_db.execute("SELECT status, COUNT(*) n FROM orders WHERE kind = 'saga' GROUP BY status")}
    return {
        "stock": one(inventory_db, "SELECT available FROM stock WHERE product_id = 100"),
        "balance": one(account_db, "SELECT balance FROM account WHERE user_id = 1"),
        "confirmedOrders": statuses.get("CONFIRMED", 0),
        "cancelledOrders": statuses.get("CANCELLED", 0),
        "pendingOrders": statuses.get("PENDING", 0),
    }
