"""
组装根（Composition Root）：唯一同时认识「端口」和「适配器」的地方。
读环境变量 STORAGE（memory 或 db）决定插哪个存储适配器。换存储，业务核心和 Web 适配器一行不改。
"""
import os
from pathlib import Path

from fastapi import FastAPI

from shop.adapters import memory, sqlite
from shop.adapters.sms import ConsoleSmsNotifier
from shop.adapters.web import create_router, domain_error_handler
from shop.application import PlaceOrderService, QueryService
from shop.domain import DomainError

STORAGE = os.environ.get("STORAGE", "memory")

if STORAGE == "db":
    Path("data").mkdir(exist_ok=True)
    db = sqlite.SqliteDatabase("data/shop.db")       # 文件数据库：重启后数据还在
    products, stock, orders = (sqlite.SqliteProductRepository(db), sqlite.SqliteStockRepository(db),
                               sqlite.SqliteOrderRepository(db))
else:
    db = memory.InMemoryDatabase()
    products, stock, orders = (memory.InMemoryProductRepository(db), memory.InMemoryStockRepository(db),
                               memory.InMemoryOrderRepository(db))

place_order = PlaceOrderService(products, stock, orders, ConsoleSmsNotifier(), tx=db)
queries = QueryService(products, stock, orders)

app = FastAPI(title="2.4 六边形架构（Python 版）")
app.include_router(create_router(place_order, queries))
app.add_exception_handler(DomainError, domain_error_handler)


@app.get("/admin/storage")
def storage():
    return {"storage": STORAGE, "orderRepository": type(orders).__name__}


@app.post("/admin/reset")
def reset():
    db.reset()
    return {"message": "数据已重置"}
