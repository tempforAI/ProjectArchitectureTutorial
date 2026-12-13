"""
订单的内部实现。注意它依赖别的模块的方式：
  - 查商品：shop.catalog.find_product（公开接口）
  - 扣库存：shop.inventory.reserve（公开接口）
  - 通知：  一个都不调用！只发布 OrderPlaced 事件，谁关心谁订阅。
"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from shop import catalog, inventory
from shop.shared import db, events
from shop.shared.reset import ResetRequested
from . import OrderPlaced

router = APIRouter()

with db.transaction() as c:
    c.execute("CREATE TABLE orders_order (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id TEXT, amount INTEGER,"
              " discount INTEGER, total INTEGER, status TEXT)")
    c.execute("CREATE TABLE orders_line (order_id INTEGER, product_id INTEGER, name TEXT, price INTEGER,"
              " quantity INTEGER)")


def _reset(_event=None) -> None:
    with db.transaction() as c:
        c.execute("DELETE FROM orders_line")
        c.execute("DELETE FROM orders_order")
        c.execute("DELETE FROM sqlite_sequence WHERE name = 'orders_order'")   # 订单号从 1 重新开始


events.subscribe(ResetRequested, _reset, sync=True)


class Item(BaseModel):
    productId: int
    quantity: int


class PlaceOrderRequest(BaseModel):
    userId: str
    items: list[Item]


def place_order(user_id: str, items: list[Item]) -> dict:
    if not items:
        raise HTTPException(400, "购物车是空的")
    with db.transaction() as c:          # 下单 + 扣库存 + 登记事件，在同一个事务里
        lines, amount = [], 0
        for it in items:
            if it.quantity <= 0:
                raise HTTPException(400, "数量必须大于 0")
            p = catalog.find_product(it.productId)
            if p is None:
                raise HTTPException(404, f"商品不存在：{it.productId}")
            inventory.reserve(p.id, it.quantity)
            lines.append({"productId": p.id, "name": p.name, "price": p.price, "quantity": it.quantity})
            amount += p.price * it.quantity
        discount = 30 if amount >= 300 else 0          # 满 300 减 30
        total = amount - discount
        cur = c.execute("INSERT INTO orders_order (user_id, amount, discount, total, status) VALUES (?, ?, ?, ?, ?)",
                        (user_id, amount, discount, total, "CREATED"))
        order_id = cur.lastrowid
        c.executemany("INSERT INTO orders_line VALUES (?, ?, ?, ?, ?)",
                      [(order_id, l["productId"], l["name"], l["price"], l["quantity"]) for l in lines])
        events.publish(OrderPlaced(order_id, user_id, total))   # 只是「广播」，不等通知模块干完
    return {"id": order_id, "userId": user_id, "lines": lines, "amount": amount,
            "discount": discount, "total": total, "status": "CREATED"}


@router.post("/orders")
def create_order(req: PlaceOrderRequest):
    try:
        return place_order(req.userId, req.items)
    except inventory.InsufficientStockError as e:
        raise HTTPException(409, str(e)) from e


@router.get("/orders/{order_id}")
def get_order(order_id: int):
    rows = db.query("SELECT * FROM orders_order WHERE id = ?", order_id)
    if not rows:
        raise HTTPException(404, f"订单不存在：{order_id}")
    o = rows[0]
    lines = [{"productId": r["product_id"], "name": r["name"], "price": r["price"], "quantity": r["quantity"]}
             for r in db.query("SELECT * FROM orders_line WHERE order_id = ?", order_id)]
    return {"id": o["id"], "userId": o["user_id"], "lines": lines, "amount": o["amount"],
            "discount": o["discount"], "total": o["total"], "status": o["status"]}
