"""
库存服务（Python / FastAPI 版）。接口、返回格式和 Java 版完全一致。

它是一个独立的程序：自己的代码、自己的数据库（inventory_db）、自己的端口，可以单独启动、单独发布。
订单服务想知道库存，只能调用这里公开的 HTTP 接口，不能直接去读 inventory_db。
"""
import logging
import os
import random
import time
from contextlib import asynccontextmanager

import psycopg
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel

DB_URL = os.getenv("DB_URL", "postgresql://app:app@localhost:5434/inventory_db")

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s inventory-service %(message)s")
log = logging.getLogger(__name__)

SCHEMA = """
CREATE TABLE IF NOT EXISTS stock (
    product_id   BIGINT PRIMARY KEY,
    name         VARCHAR(100) NOT NULL,
    available    INT NOT NULL CHECK (available >= 0),
    reserved     INT NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS reservation (
    order_ref    VARCHAR(64) PRIMARY KEY,
    product_id   BIGINT NOT NULL,
    quantity     INT NOT NULL,
    status       VARCHAR(16) NOT NULL,
    created_at   TIMESTAMP NOT NULL DEFAULT now()
);
INSERT INTO stock (product_id, name, available) VALUES
    (1, '机械键盘', 10), (2, '无线鼠标', 5), (3, '显示器', 2)
ON CONFLICT (product_id) DO NOTHING;
"""


def connect() -> psycopg.Connection:
    # 为了让代码一眼能看懂，每个请求开一个连接。生产环境要用连接池（psycopg_pool / HikariCP）
    return psycopg.connect(DB_URL)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    with connect() as conn:          # 启动时建表并放入演示数据
        conn.execute(SCHEMA)
    yield


app = FastAPI(title="库存服务 inventory-service", lifespan=lifespan)


# ---------- 故障注入：让库存服务故意变慢或随机出错 ----------
chaos = {"delayMs": 0, "failRate": 0.0}


def maybe_misbehave() -> None:
    if chaos["delayMs"] > 0:
        time.sleep(chaos["delayMs"] / 1000)
    if chaos["failRate"] > 0 and random.random() < chaos["failRate"]:
        raise HTTPException(500, "库存服务内部错误（故障注入）")


def stock_row(r) -> dict:
    return {"productId": r[0], "name": r[1], "available": r[2], "reserved": r[3]}


def get_stock(conn, product_id: int) -> dict:
    r = conn.execute("SELECT product_id, name, available, reserved FROM stock WHERE product_id = %s",
                     (product_id,)).fetchone()
    if r is None:
        raise HTTPException(404, "商品不存在")
    return stock_row(r)


# ---------- 对外接口：这是库存服务和别的服务之间的「合同」 ----------

@app.get("/inventory")
def list_stock():
    with connect() as conn:
        rows = conn.execute("SELECT product_id, name, available, reserved FROM stock ORDER BY product_id").fetchall()
        return [stock_row(r) for r in rows]


@app.get("/inventory/{product_id}")
def stock(product_id: int):
    with connect() as conn:
        return get_stock(conn, product_id)


class ReserveRequest(BaseModel):
    orderRef: str
    productId: int
    quantity: int


@app.post("/inventory/reserve")
def reserve(req: ReserveRequest, x_request_id: str = Header("-")):
    """
    预留库存（下单时调用）。
    1. 同一个 orderRef 已经预留过，直接返回上次的结果：调用方超时重试时不会重复扣库存（幂等）。
    2. 用一条带条件的 UPDATE 扣库存：available >= 数量 才扣，数据库保证不会扣成负数。
    """
    log.info("[%s] 预留库存 orderRef=%s productId=%s quantity=%s", x_request_id, req.orderRef, req.productId,
             req.quantity)
    maybe_misbehave()
    if req.quantity <= 0:
        raise HTTPException(400, "数量必须大于 0")
    # with connect() 结束时自动提交事务；中途抛异常则回滚。这个事务只管得了库存服务自己的数据库
    with connect() as conn:
        existing = conn.execute("SELECT status FROM reservation WHERE order_ref = %s", (req.orderRef,)).fetchone()
        if existing:
            return {**get_stock(conn, req.productId), "orderRef": req.orderRef, "status": existing[0],
                    "idempotent": True}
        cur = conn.execute(
            "UPDATE stock SET available = available - %(q)s, reserved = reserved + %(q)s "
            "WHERE product_id = %(pid)s AND available >= %(q)s",
            {"q": req.quantity, "pid": req.productId})
        if cur.rowcount == 0:
            get_stock(conn, req.productId)          # 商品不存在时这里会抛 404
            raise HTTPException(409, "库存不足")
        conn.execute("INSERT INTO reservation (order_ref, product_id, quantity, status) VALUES (%s, %s, %s, 'RESERVED')",
                     (req.orderRef, req.productId, req.quantity))
        return {**get_stock(conn, req.productId), "orderRef": req.orderRef, "status": "RESERVED", "idempotent": False}


class ReleaseRequest(BaseModel):
    orderRef: str


@app.post("/inventory/release")
def release(req: ReleaseRequest, x_request_id: str = Header("-")):
    """释放库存（补偿操作）：订单创建失败或取消时，把预留的库存还回去。已经释放过就什么也不做（幂等）。"""
    log.info("[%s] 释放库存（补偿） orderRef=%s", x_request_id, req.orderRef)
    with connect() as conn:
        r = conn.execute("SELECT product_id, quantity, status FROM reservation WHERE order_ref = %s FOR UPDATE",
                         (req.orderRef,)).fetchone()
        if r is None:
            raise HTTPException(404, "没有这个预留记录")
        product_id, quantity, status = r
        if status == "RESERVED":
            conn.execute("UPDATE stock SET available = available + %s, reserved = reserved - %s WHERE product_id = %s",
                         (quantity, quantity, product_id))
            conn.execute("UPDATE reservation SET status = 'RELEASED' WHERE order_ref = %s", (req.orderRef,))
        return {**get_stock(conn, product_id), "orderRef": req.orderRef, "status": "RELEASED"}


class ChaosRequest(BaseModel):
    delayMs: int = 0
    failRate: float = 0.0


@app.post("/admin/chaos")
def set_chaos(req: ChaosRequest):
    chaos["delayMs"] = max(0, req.delayMs)
    chaos["failRate"] = min(1.0, max(0.0, req.failRate))
    return chaos


@app.post("/admin/reset")
def reset():
    """演示用：把库存恢复成初始数据，方便反复运行 scripts/demo.py"""
    chaos.update(delayMs=0, failRate=0.0)
    with connect() as conn:
        conn.execute("DELETE FROM reservation")
        conn.execute("UPDATE stock SET available = CASE product_id WHEN 1 THEN 10 WHEN 2 THEN 5 ELSE 2 END, reserved = 0")
    return {"message": "演示数据已重置"}


@app.get("/health")
def health():
    return {"service": "inventory-service", "status": "UP"}
