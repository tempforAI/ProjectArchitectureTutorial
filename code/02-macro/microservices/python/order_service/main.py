"""
订单服务（Python / FastAPI 版）。接口、返回格式和 Java 版完全一致。

和单体相比，最大的不同是：「扣库存」和「保存订单」分别发生在两个服务、两个数据库里，
没有一个数据库事务能把它们包在一起，所以要自己处理「一半成功、一半失败」的情况。
"""
import logging
import os
import uuid
from contextlib import asynccontextmanager

import httpx
import psycopg
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel

DB_URL = os.getenv("DB_URL", "postgresql://app:app@localhost:5433/order_db")
# 库存服务在哪里。真实项目里不会写死地址，而是去注册中心（Nacos、Consul、Kubernetes Service）按名字查
INVENTORY_URL = os.getenv("INVENTORY_URL", "http://localhost:8082")
INVENTORY_TIMEOUT = int(os.getenv("INVENTORY_TIMEOUT_MS", "2000")) / 1000

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s order-service %(message)s")
log = logging.getLogger(__name__)

SCHEMA = """
CREATE TABLE IF NOT EXISTS orders (
    id            BIGSERIAL PRIMARY KEY,
    order_ref     VARCHAR(64) NOT NULL UNIQUE,
    user_id       BIGINT NOT NULL,
    product_id    BIGINT NOT NULL,
    product_name  VARCHAR(100) NOT NULL,
    quantity      INT NOT NULL,
    status        VARCHAR(16) NOT NULL,
    created_at    TIMESTAMP NOT NULL DEFAULT now()
);
"""


def connect() -> psycopg.Connection:
    return psycopg.connect(DB_URL)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    with connect() as conn:
        conn.execute(SCHEMA)
    yield


app = FastAPI(title="订单服务 order-service", lifespan=lifespan)


# ---------- 调用库存服务的客户端 ----------
# 在单体里，这只是一次普通的函数调用；拆成微服务后，它变成了一次网络请求，
# 于是多出了单体里不存在的结果：对方说「不行」、对方没回应（超时）、对方出错。

class Rejected(Exception):
    """对方明确拒绝（比如库存不足）：这是业务结果，不是故障"""


class Unavailable(Exception):
    """对方不可用（超时、连不上、5xx）：这是分布式系统特有的故障"""


# 一定要设超时！不设超时，库存服务一卡住，订单服务的线程会全部卡在这里等，最后自己也挂掉（雪崩）
http = httpx.Client(base_url=INVENTORY_URL, timeout=INVENTORY_TIMEOUT)


def call_inventory(path: str, request_id: str, body: dict) -> dict:
    try:
        resp = http.post(path, json=body, headers={"X-Request-Id": request_id})
    except httpx.TransportError as e:   # 连不上、读超时都会走到这里。注意：超时只代表「不知道结果」，不代表「对方没做」
        raise Unavailable(f"库存服务没有响应：{type(e).__name__}") from e
    if 400 <= resp.status_code < 500:
        raise Rejected(resp.json().get("detail", "库存服务拒绝了请求"))
    if resp.status_code >= 500:
        raise Unavailable(f"库存服务出错：HTTP {resp.status_code}")
    return resp.json()


def row(r) -> dict:
    return {"id": r[0], "orderRef": r[1], "userId": r[2], "productId": r[3], "productName": r[4],
            "quantity": r[5], "status": r[6]}


COLUMNS = "id, order_ref, user_id, product_id, product_name, quantity, status"


# ---------- 对外接口 ----------

class PlaceOrder(BaseModel):
    userId: int
    productId: int
    quantity: int
    failAfterReserve: bool = False      # 演示用：模拟「库存扣了，但保存订单失败」


@app.post("/orders", status_code=201)
def place_order(req: PlaceOrder, x_request_id: str = Header("-")):
    order_ref = "ORD-" + uuid.uuid4().hex[:8]

    # 第 1 步：远程调用库存服务预留库存。可能成功、被拒绝（库存不足）、或者超时出错
    try:
        reserved = call_inventory("/inventory/reserve", x_request_id,
                                  {"orderRef": order_ref, "productId": req.productId, "quantity": req.quantity})
    except (Rejected, Unavailable) as e:
        log.warning("[%s] 预留库存失败：%s", x_request_id, e)
        # 降级：库存服务不可用时，给用户一个清楚的提示，而不是让请求一直挂着
        raise HTTPException(409 if isinstance(e, Rejected) else 503, str(e))

    # 第 2 步：在订单服务自己的数据库里保存订单
    try:
        if req.failAfterReserve:
            raise RuntimeError("模拟：保存订单时数据库出错")
        with connect() as conn:
            r = conn.execute(
                "INSERT INTO orders (order_ref, user_id, product_id, product_name, quantity, status) "
                f"VALUES (%s, %s, %s, %s, %s, 'CREATED') RETURNING {COLUMNS}",
                (order_ref, req.userId, req.productId, reserved["name"], req.quantity)).fetchone()
        log.info("[%s] 订单 %s 创建成功", x_request_id, order_ref)
        return row(r)
    except Exception as e:
        # 第 3 步（补偿）：订单没存成，必须把刚才预留的库存还回去，否则库存就「凭空少了」
        log.error("[%s] 保存订单失败，开始补偿：释放库存 %s", x_request_id, order_ref)
        try:
            call_inventory("/inventory/release", x_request_id, {"orderRef": order_ref})
        except (Rejected, Unavailable) as release_error:
            # 补偿也失败了：只能记下来，交给定时对账任务或人工处理（第 5 章详细讲分布式事务）
            log.error("[%s] 补偿失败，需要对账：%s", x_request_id, release_error)
        raise HTTPException(500, f"下单失败，已释放预留的库存：{e}")


@app.get("/orders/{order_id}")
def get_order(order_id: int):
    with connect() as conn:
        r = conn.execute(f"SELECT {COLUMNS} FROM orders WHERE id = %s", (order_id,)).fetchone()
    if r is None:
        raise HTTPException(404, "订单不存在")
    return row(r)


@app.get("/orders")
def list_orders():
    """查订单只读订单服务自己的库：库存服务挂了，这个接口照样能用（故障隔离）"""
    with connect() as conn:
        rows = conn.execute(f"SELECT {COLUMNS} FROM orders ORDER BY id DESC LIMIT 20").fetchall()
    return [row(r) for r in rows]


@app.get("/health")
def health():
    return {"service": "order-service", "status": "UP"}
