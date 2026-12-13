"""
订单服务自己的数据库。商品表、库存表已经不在这里了：要价格调商品服务，要扣库存调库存服务。

默认用 SQLite 文件（什么都不用装）；设置 DB_URL 换成 MySQL，比如：
    DB_URL=mysql+pymysql://shop:shop@localhost:3306/order_python
"""
from __future__ import annotations

import os
import sqlite3
from datetime import datetime
from decimal import Decimal

from sqlalchemy import BigInteger, Column, DateTime, Integer, MetaData, Numeric, String, Table, create_engine, text

DB_URL = os.getenv("DB_URL", "sqlite:///./order.db")
sqlite3.register_adapter(Decimal, str)
sqlite3.register_adapter(datetime, lambda d: d.isoformat(" "))
_kwargs = {"connect_args": {"check_same_thread": False, "timeout": 30}} if DB_URL.startswith("sqlite") else \
    {"pool_size": 20, "pool_recycle": 3600}
engine = create_engine(DB_URL, **_kwargs)
ID = BigInteger().with_variant(Integer, "sqlite")
metadata = MetaData()

# 订单。v4 多了两个状态：PENDING（已建单、正在扣库存）和 CANCELLED（扣库存失败或出错，已取消）
orders = Table("orders", metadata,
               Column("id", ID, primary_key=True, autoincrement=True),
               Column("user_id", BigInteger, nullable=False),
               Column("product_id", BigInteger, nullable=False),
               Column("product_name", String(100), nullable=False),   # 下单时的商品名快照
               Column("quantity", Integer, nullable=False),
               Column("amount", Numeric(10, 2), nullable=False),
               Column("status", String(20), nullable=False),          # PENDING / UNPAID / PAID / CANCELLED
               Column("cancel_reason", String(200)),
               Column("trade_no", String(64)),
               Column("created_at", DateTime, nullable=False),
               Column("paid_at", DateTime))

# 下面四张表跟着履约消费者，暂时还在订单服务的库里（将来拆出履约服务时一起搬走）
user_points = Table("user_points", metadata,
                    Column("user_id", ID, primary_key=True, autoincrement=False),
                    Column("points", Integer, nullable=False))
notification = Table("notification", metadata,
                     Column("id", ID, primary_key=True, autoincrement=True),
                     Column("order_id", BigInteger, nullable=False),
                     Column("user_id", BigInteger, nullable=False),
                     Column("content", String(200), nullable=False),
                     Column("created_at", DateTime, nullable=False))
shipment = Table("shipment", metadata,
                 Column("id", ID, primary_key=True, autoincrement=True),
                 Column("order_id", BigInteger, nullable=False, unique=True),
                 Column("tracking_no", String(64), nullable=False),
                 Column("created_at", DateTime, nullable=False))
consumed_event = Table("consumed_event", metadata,
                       Column("consumer", String(50), primary_key=True),
                       Column("event_id", String(100), primary_key=True),
                       Column("created_at", DateTime, nullable=False))

# v5 新增：秒杀请求号 → 订单号。秒杀接口只在 Redis 里抢到名额、发出消息，订单是消费者异步建的。
# request_id 是主键：同一条消息被消费两次，第二次插不进来，就知道「这单已经建过了」（幂等）
seckill_request = Table("seckill_request", metadata,
                        Column("request_id", ID, primary_key=True, autoincrement=False),
                        Column("order_id", BigInteger, nullable=False),
                        Column("created_at", DateTime, nullable=False))


def init_db() -> None:
    metadata.create_all(engine)
