"""
库存服务自己的数据库：只有和库存有关的两张表。

默认用 SQLite 文件（什么都不用装）；设置 DB_URL 换成 MySQL，比如：
    DB_URL=mysql+pymysql://shop:shop@localhost:3306/inventory_python
"""
from __future__ import annotations

import os
import sqlite3
from datetime import datetime
from decimal import Decimal

from sqlalchemy import BigInteger, Column, DateTime, Integer, MetaData, Numeric, String, Table, create_engine, text

DB_URL = os.getenv("DB_URL", "sqlite:///./inventory.db")
sqlite3.register_adapter(Decimal, str)
sqlite3.register_adapter(datetime, lambda d: d.isoformat(" "))
_kwargs = {"connect_args": {"check_same_thread": False, "timeout": 30}} if DB_URL.startswith("sqlite") else \
    {"pool_size": 20, "pool_recycle": 3600}
engine = create_engine(DB_URL, **_kwargs)
ID = BigInteger().with_variant(Integer, "sqlite")
metadata = MetaData()

inventory = Table("inventory", metadata,
                  Column("product_id", ID, primary_key=True, autoincrement=False),
                  Column("stock", Integer, nullable=False))

# v4 新增：库存流水。一个订单在这里最多一行，用来做到「扣减、释放都幂等」：
#   DEDUCTED 已扣减；RELEASED 已释放（或者「扣减还没到，取消先到了」时留下的占位记录）
inventory_log = Table("inventory_log", metadata,
                      Column("order_id", ID, primary_key=True, autoincrement=False),
                      Column("product_id", BigInteger, nullable=False),
                      Column("quantity", Integer, nullable=False),
                      Column("status", String(20), nullable=False),
                      Column("updated_at", DateTime, nullable=False))


def init_db() -> None:
    """建表；库存表为空时放进示例库存，商品编号和商品服务的 5 件示例商品对应"""
    metadata.create_all(engine)
    with engine.begin() as conn:
        if conn.execute(text("SELECT COUNT(*) FROM inventory")).scalar() == 0:
            for pid, stock in [(1, 100), (2, 50), (3, 200), (4, 80), (5, 10), (6, 50)]:
                conn.execute(text("INSERT INTO inventory (product_id, stock) VALUES (:p, :s)"), {"p": pid, "s": stock})
