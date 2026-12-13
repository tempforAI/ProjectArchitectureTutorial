"""商品目录的内部实现：只读写 catalog_ 开头的表。别的模块不许 import 这个文件。"""
from fastapi import APIRouter

from shop.shared import db, events
from shop.shared.reset import ResetRequested
from . import ProductView

router = APIRouter()

with db.transaction() as c:
    c.execute("CREATE TABLE catalog_product (id INTEGER PRIMARY KEY, name TEXT, price INTEGER)")


def _seed(_event=None) -> None:
    with db.transaction() as c:
        c.execute("DELETE FROM catalog_product")
        c.executemany("INSERT INTO catalog_product VALUES (?, ?, ?)",
                      [(1, "机械键盘", 299), (2, "无线鼠标", 99), (3, "显示器", 1299)])


_seed()
events.subscribe(ResetRequested, _seed, sync=True)


def find_product(product_id: int) -> ProductView | None:
    rows = db.query("SELECT id, name, price FROM catalog_product WHERE id = ?", product_id)
    return ProductView(**dict(rows[0])) if rows else None


def list_products() -> list[ProductView]:
    return [ProductView(**dict(r)) for r in db.query("SELECT id, name, price FROM catalog_product ORDER BY id")]


@router.get("/products")
def products():
    return [p.__dict__ for p in list_products()]
