"""贫血写法：同一个需求，规则、SQL、金额计算都堆在一个函数里。

它能跑，对外行为也和充血版一致（测试会证明）。问题是：
    - 直接收 web 层的 PlaceOrderRequest、返回 OrderResponse，被 HTTP 绑住了
    - 订单只是一个 dict，谁都能改 total_cents，规则守不守得住看每个调用方自觉
    - 下一个要下单的入口（后台补单、批量导入）很容易漏抄一条规则
业务简单时这样写完全没问题，见正文 3.6.6。
"""
from __future__ import annotations

import sqlite3

from .domain import DomainError
from .infrastructure import transaction
from .schemas import LineOut, OrderResponse, PlaceOrderRequest, yuan


def place_order_anemic(conn: sqlite3.Connection, req: PlaceOrderRequest) -> OrderResponse:
    with transaction(conn):
        order: dict = {"status": None, "total_cents": 0, "lines": []}
        for item in req.items:
            row = conn.execute(
                "SELECT name, price_cents FROM product WHERE sku = ?", (item.sku,)
            ).fetchone()
            if row is None:
                raise DomainError("PRODUCT_NOT_FOUND", f"商品 {item.sku} 不存在")
            existing = next((l for l in order["lines"] if l["sku"] == item.sku), None)
            if existing:
                merged = existing["quantity"] + item.quantity
                if merged > 99:
                    raise DomainError("LINE_QUANTITY_LIMIT",
                                      f"{item.sku} 合并后数量 {merged} 超过单行上限 99")
                existing["quantity"] = merged
            else:
                if len(order["lines"]) >= 20:
                    raise DomainError("TOO_MANY_LINES", "一张订单最多 20 种商品")
                order["lines"].append({"sku": item.sku, "name": row["name"],
                                       "unit_price_cents": row["price_cents"],
                                       "quantity": item.quantity})
            total = sum(l["unit_price_cents"] * l["quantity"] for l in order["lines"])
            if total > 5_000_000:
                raise DomainError("TOTAL_LIMIT", "单笔订单不能超过 5 万元，请拆单")
            order["total_cents"] = total
        order["status"] = "PLACED"
        for l in order["lines"]:
            cur = conn.execute(
                "UPDATE product SET stock = stock - ? WHERE sku = ? AND stock >= ?",
                (l["quantity"], l["sku"], l["quantity"]),
            )
            if cur.rowcount != 1:
                raise DomainError("INSUFFICIENT_STOCK", f"{l['name']} 库存不足")
        cur = conn.execute(
            "INSERT INTO orders (status, total_cents, source) VALUES (?, ?, 'anemic')",
            (order["status"], order["total_cents"]),
        )
        order_id = cur.lastrowid
        conn.executemany(
            "INSERT INTO order_line VALUES (?, ?, ?, ?, ?)",
            [(order_id, l["sku"], l["name"], l["unit_price_cents"], l["quantity"])
             for l in order["lines"]],
        )
    return OrderResponse(
        id=order_id, status=order["status"], total_cents=order["total_cents"],
        total=yuan(order["total_cents"]),
        lines=[LineOut(sku=l["sku"], name=l["name"], quantity=l["quantity"],
                       subtotal_cents=l["unit_price_cents"] * l["quantity"])
               for l in order["lines"]],
    )
