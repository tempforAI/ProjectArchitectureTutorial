"""【商品模块】商品列表、商品详情"""
from __future__ import annotations

from sqlalchemy import text

from .db import engine
from .errors import ApiError
from .util import money


def list_all() -> list[dict]:
    with engine.connect() as conn:
        rows = conn.execute(text("SELECT id, name, price, description FROM product ORDER BY id")).mappings().all()
    return [{**r, "price": money(r["price"])} for r in rows]


def find(conn, pid: int) -> dict | None:
    """轻量查询：只查商品表，下单时核对价格用"""
    r = conn.execute(text("SELECT id, name, price, description FROM product WHERE id = :i"), {"i": pid}).mappings().first()
    return None if r is None else {**r, "price": money(r["price"])}


def detail(pid: int, use_cache: bool = True) -> dict:
    """商品详情 = 缓存里的商品信息 + Redis 里的实时库存。v1 这里每次都查数据库"""
    from . import product_cache, redis_stock      # 在函数里导入，避免和 product_cache 互相导入
    p, source = product_cache.get(pid, use_cache)
    if p is None:
        raise ApiError(404, "商品不存在")
    return {**p, "stock": redis_stock.stock_of(pid), "source": source}


def update(pid: int, name: str, price) -> None:
    """改商品：先改数据库，再删缓存（为什么是这个顺序，见第 4 章 4.1.5 节）"""
    from . import product_cache
    with engine.begin() as conn:
        res = conn.execute(text("UPDATE product SET name = :n, price = :p WHERE id = :i"),
                           {"n": name, "p": money(price), "i": pid})
    if res.rowcount != 1:
        raise ApiError(404, "商品不存在")
    product_cache.evict(pid)
