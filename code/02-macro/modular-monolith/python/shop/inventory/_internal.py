"""库存的内部实现：只读写 inventory_ 开头的表。"""
from fastapi import APIRouter

from shop.shared import db, events
from shop.shared.reset import ResetRequested
from . import InsufficientStockError

router = APIRouter()

with db.transaction() as c:
    c.execute("CREATE TABLE inventory_stock (product_id INTEGER PRIMARY KEY, quantity INTEGER)")


def _seed(_event=None) -> None:
    with db.transaction() as c:
        c.execute("DELETE FROM inventory_stock")
        c.executemany("INSERT INTO inventory_stock VALUES (?, ?)", [(1, 10), (2, 5), (3, 2)])


_seed()
events.subscribe(ResetRequested, _seed, sync=True)


def reserve(product_id: int, quantity: int) -> None:
    if not db.in_transaction():
        # 对应 Java 版的 Propagation.MANDATORY：扣库存必须跟着下单的事务走
        raise RuntimeError("reserve() 必须在调用方的事务里执行")
    with db.transaction() as c:
        # 条件更新：库存够才扣，一条 SQL 搞定，不会超卖
        cur = c.execute("UPDATE inventory_stock SET quantity = quantity - ? WHERE product_id = ? AND quantity >= ?",
                        (quantity, product_id, quantity))
        if cur.rowcount == 0:
            left = c.execute("SELECT quantity FROM inventory_stock WHERE product_id = ?", (product_id,)).fetchone()
            raise InsufficientStockError(f"库存不足：商品 {product_id} 只剩 {left[0] if left else 0} 件")


def stock_levels() -> dict[str, int]:
    return {str(r["product_id"]): r["quantity"]
            for r in db.query("SELECT product_id, quantity FROM inventory_stock ORDER BY product_id")}


@router.get("/inventory")
def inventory():
    return stock_levels()
