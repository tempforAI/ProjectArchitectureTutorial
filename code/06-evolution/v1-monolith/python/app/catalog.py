"""【商品模块】商品列表、商品详情"""
from __future__ import annotations

from sqlalchemy import text

from . import inventory
from .db import db_load, engine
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


def detail(pid: int) -> dict:
    """
    商品详情页：商品信息 + 库存。真实项目还会查图片、评价汇总等，是个「重查询」，
    用 db_load 模拟它的耗时和数据库的承载上限。v1 每次都查数据库；v2 会在这里加 Redis 缓存。
    """
    db_load.heavy_query()
    with engine.connect() as conn:
        p = find(conn, pid)
        if p is None:
            raise ApiError(404, "商品不存在")
        return {**p, "stock": inventory.stock_of(conn, pid)}
