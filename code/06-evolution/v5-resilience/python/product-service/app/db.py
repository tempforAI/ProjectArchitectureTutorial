"""
商品服务自己的数据库：只有商品表。库存在库存服务的库里，这里不能 JOIN 了。

默认用 SQLite 文件（什么都不用装）；设置 DB_URL 换成 MySQL，比如：
    DB_URL=mysql+pymysql://shop:shop@localhost:3306/product_python
"""
from __future__ import annotations

import os
import sqlite3
from datetime import datetime
from decimal import Decimal

from sqlalchemy import BigInteger, Column, DateTime, Integer, MetaData, Numeric, String, Table, create_engine, text

DB_URL = os.getenv("DB_URL", "sqlite:///./product.db")
sqlite3.register_adapter(Decimal, str)
sqlite3.register_adapter(datetime, lambda d: d.isoformat(" "))
_kwargs = {"connect_args": {"check_same_thread": False, "timeout": 30}} if DB_URL.startswith("sqlite") else \
    {"pool_size": 20, "pool_recycle": 3600}
engine = create_engine(DB_URL, **_kwargs)
ID = BigInteger().with_variant(Integer, "sqlite")
metadata = MetaData()

product = Table("product", metadata,
                Column("id", ID, primary_key=True),
                Column("name", String(100), nullable=False),
                Column("price", Numeric(10, 2), nullable=False),
                Column("description", String(500)))

SEEDS = [
    (1, "机械键盘", "299.00", "87 键，茶轴"),
    (2, "降噪耳机", "899.00", "主动降噪，续航 30 小时"),
    (3, "保温杯", "59.00", "500ml，保温 12 小时"),
    (4, "双肩包", "199.00", "15 寸电脑仓"),
    (5, "限量球鞋", "1299.00", "限量发售，每人限购一双"),
    (6, "限量手办", "499.00", "v5 新增的秒杀商品，每人限购一个"),
]


def init_db() -> None:
    metadata.create_all(engine)
    with engine.begin() as conn:
        if conn.execute(text("SELECT COUNT(*) FROM product")).scalar() == 0:
            for pid, name, price, desc in SEEDS:
                conn.execute(text("INSERT INTO product (id, name, price, description) VALUES (:i, :n, :p, :d)"),
                             {"i": pid, "n": name, "p": Decimal(price), "d": desc})
