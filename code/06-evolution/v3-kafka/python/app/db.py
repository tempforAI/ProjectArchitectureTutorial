"""
数据库：连接、建表、示例数据，以及「数据库承载能力」的模拟。

默认用 SQLite（一个本地文件，什么都不用装）；设置环境变量 DB_URL 可以换成 MySQL：
    DB_URL=mysql+pymysql://shop:shop@localhost:3306/shop_python
用 SQLAlchemy 的「Core」写法：表结构用 Python 定义（SQLite 和 MySQL 通用），
查询直接写 SQL（text()），和 Java 版的 JdbcTemplate 一一对应，方便对照。
"""
from __future__ import annotations

import os
import sqlite3
import threading
import time
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (BigInteger, Column, DateTime, Integer, MetaData, Numeric, String, Table, create_engine,
                        text)

DB_URL = os.getenv("DB_URL", "sqlite:///./shop.db")

# SQLite 的驱动不认识 Decimal 和 datetime，告诉它怎么存：金额存成字符串（不丢精度），时间存成 ISO 字符串
sqlite3.register_adapter(Decimal, str)
sqlite3.register_adapter(datetime, lambda d: d.isoformat(" "))

# SQLite 需要允许多线程共用连接，并在写冲突时最多等 30 秒，而不是立刻报 database is locked
_kwargs = {"connect_args": {"check_same_thread": False, "timeout": 30}} if DB_URL.startswith("sqlite") else \
    {"pool_size": 20, "pool_recycle": 3600}
engine = create_engine(DB_URL, **_kwargs)

# SQLite 里 BIGINT 主键不会自增，只有 INTEGER 会；with_variant 让两种数据库都正确自增
ID = BigInteger().with_variant(Integer, "sqlite")

metadata = MetaData()

# 【商品模块】
product = Table("product", metadata,
                Column("id", ID, primary_key=True),
                Column("name", String(100), nullable=False),
                Column("price", Numeric(10, 2), nullable=False),
                Column("description", String(500)))

# 【库存模块】
inventory = Table("inventory", metadata,
                  Column("product_id", ID, primary_key=True, autoincrement=False),
                  Column("stock", Integer, nullable=False))

# 【订单模块】
orders = Table("orders", metadata,
               Column("id", ID, primary_key=True, autoincrement=True),
               Column("user_id", BigInteger, nullable=False),
               Column("product_id", BigInteger, nullable=False),
               Column("quantity", Integer, nullable=False),
               Column("amount", Numeric(10, 2), nullable=False),
               Column("status", String(20), nullable=False),   # UNPAID 待支付 / PAID 已支付
               Column("trade_no", String(64)),                 # 支付平台流水号
               Column("created_at", DateTime, nullable=False),
               Column("paid_at", DateTime))

# 【会员模块】积分
user_points = Table("user_points", metadata,
                    Column("user_id", ID, primary_key=True, autoincrement=False),
                    Column("points", Integer, nullable=False))

# 【通知模块】
notification = Table("notification", metadata,
                     Column("id", ID, primary_key=True, autoincrement=True),
                     Column("order_id", BigInteger, nullable=False),
                     Column("user_id", BigInteger, nullable=False),
                     Column("content", String(200), nullable=False),
                     Column("created_at", DateTime, nullable=False))

# 【物流模块】一个订单只能有一个物流单
shipment = Table("shipment", metadata,
                 Column("id", ID, primary_key=True, autoincrement=True),
                 Column("order_id", BigInteger, nullable=False, unique=True),
                 Column("tracking_no", String(64), nullable=False),
                 Column("created_at", DateTime, nullable=False))

# v3 新增：消费记录表。(消费者名, 事件id) 是联合主键，同一个消费者处理同一个事件只能插入一次，
# 这是「幂等消费」的关键，见 consumers.py
consumed_event = Table("consumed_event", metadata,
                       Column("consumer", String(50), primary_key=True),
                       Column("event_id", String(100), primary_key=True),
                       Column("created_at", DateTime, nullable=False))

SEEDS = [
    (1, "机械键盘", "299.00", "87 键，茶轴", 100),
    (2, "降噪耳机", "899.00", "主动降噪，续航 30 小时", 50),
    (3, "保温杯", "59.00", "500ml，保温 12 小时", 200),
    (4, "双肩包", "199.00", "15 寸电脑仓", 80),
    (5, "限量球鞋", "1299.00", "限量发售，每人限购一双", 10),
]


def init_db() -> None:
    """建表（已存在就跳过），商品表为空时放进 5 件示例商品"""
    metadata.create_all(engine)
    with engine.begin() as conn:
        if conn.execute(text("SELECT COUNT(*) FROM product")).scalar() == 0:
            for pid, name, price, desc, stock in SEEDS:
                conn.execute(text("INSERT INTO product (id, name, price, description) VALUES (:i, :n, :p, :d)"),
                             {"i": pid, "n": name, "p": Decimal(price), "d": desc})
                conn.execute(text("INSERT INTO inventory (product_id, stock) VALUES (:i, :s)"),
                             {"i": pid, "s": stock})


class DbLoadSimulator:
    """
    模拟「数据库的承载能力」。

    真实的商品详情页要查商品、库存、图片、评价汇总好几张表，一次几十毫秒；数据库同一时刻
    只能高效处理有限个这样的查询，多出来的要排队。SQLite 太快看不出来，所以用
    「信号量 + 睡眠」模拟：一次重查询 30 毫秒，同时最多 10 个。
    理论上限 = 10 / 0.03 秒 ≈ 333 次每秒，压测时你会看到 v1 卡在这个数附近。
    """

    def __init__(self, latency_ms: int, max_concurrency: int) -> None:
        self.latency = latency_ms / 1000
        self.permits = threading.Semaphore(max_concurrency)

    def heavy_query(self) -> None:
        with self.permits:              # 数据库忙不过来时，在这里排队
            time.sleep(self.latency)


db_load = DbLoadSimulator(int(os.getenv("DB_LATENCY_MS", "30")), int(os.getenv("DB_MAX_CONCURRENCY", "10")))
