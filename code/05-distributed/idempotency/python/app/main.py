"""
幂等范例（Python / FastAPI 版）

对应正文：chapters/05-distributed/03-idempotency.md

同一个请求来两次（用户连点、网关超时重试、消息队列重复投递），结果要和来一次一样。
本程序演示四种最常用的幂等手段：

1. 幂等键 + 唯一索引：客户端每次「下单」带一个唯一的 Idempotency-Key，数据库对它建唯一索引
   （顺便演示「先查再插」为什么在并发下没用）
2. Token 机制：进入下单页时先领一个令牌，提交时「删令牌成功」才算数（Redis DEL 是原子的）
3. 状态机防重：支付只能从「已创建」变成「已支付」，用带条件的 UPDATE 实现
4. 消息消费去重：消息 id 写进「已消费」表，和业务操作放在同一个数据库事务里

存储：Redis 放 Token；SQLite（内存模式）当数据库，演示唯一索引和事务。
Java 版用的是 H2 内存数据库，表结构和 SQL 基本一样（只有自增主键的写法不同）。
"""
from __future__ import annotations

import asyncio
import os
import sqlite3
import uuid

import redis.asyncio as redis
from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
TOKEN_TTL_SECONDS = 300          # 下单令牌 5 分钟内有效

app = FastAPI(title="幂等范例（Python）")
r = redis.from_url(REDIS_URL, decode_responses=True)

# ---------------------------------------------------------------------------
# 数据库：一个内存 SQLite 连接。FastAPI 的 async 接口都跑在同一个事件循环线程里，
# 两次 await 之间的同步代码不会被别的请求打断，所以下面 BEGIN ... COMMIT 之间没有 await，就是一个完整事务。
# ---------------------------------------------------------------------------
db = sqlite3.connect(":memory:", check_same_thread=False, isolation_level=None)   # 自动提交，事务手动控制
db.row_factory = sqlite3.Row
SCHEMA = """
CREATE TABLE orders (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    request_id  VARCHAR(64),                      -- 幂等键（客户端生成）
    user_id     INTEGER NOT NULL,
    product_id  INTEGER NOT NULL,
    amount      DECIMAL(10, 2) NOT NULL,
    status      VARCHAR(16) NOT NULL DEFAULT 'CREATED'   -- CREATED / PAID / CANCELLED
);
-- 关键：幂等键上的唯一索引。并发再多，数据库也只允许插入一行
CREATE UNIQUE INDEX uk_orders_request_id ON orders(request_id);

-- 对照组：没有唯一索引的订单表，用来演示「先查再插」挡不住并发
CREATE TABLE orders_naive (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    request_id  VARCHAR(64),
    user_id     INTEGER NOT NULL,
    product_id  INTEGER NOT NULL,
    amount      DECIMAL(10, 2) NOT NULL
);

-- 消息消费记录：message_id 是主键，同一条消息只能插入一次
CREATE TABLE consumed_message (
    message_id  VARCHAR(64) PRIMARY KEY,
    consumed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE user_points (
    user_id INTEGER PRIMARY KEY,
    points  INTEGER NOT NULL
);
"""


def init_db() -> None:
    for t in ("orders", "orders_naive", "consumed_message", "user_points"):
        db.execute(f"DROP TABLE IF EXISTS {t}")
    db.executescript(SCHEMA)


init_db()


class OrderRequest(BaseModel):
    userId: int
    productId: int
    amount: float


class PointsMessage(BaseModel):
    messageId: str
    userId: int
    points: int


def insert_order(request_id: str | None, body: OrderRequest) -> int:
    cur = db.execute("INSERT INTO orders(request_id, user_id, product_id, amount) VALUES (?, ?, ?, ?)",
                     (request_id, body.userId, body.productId, body.amount))
    return cur.lastrowid


# ---------------------------------------------------------------------------
# 1. 幂等键 + 唯一索引
# ---------------------------------------------------------------------------
@app.post("/orders/naive")
async def create_order_naive(body: OrderRequest, idempotency_key: str = Header(...)):
    """❌ 反面教材：先查一下有没有，没有再插入。并发时两个请求都会「查到没有」，然后都插入"""
    row = db.execute("SELECT id FROM orders_naive WHERE request_id = ?", (idempotency_key,)).fetchone()
    if row:
        return {"orderId": row["id"], "duplicate": True, "message": "查到已经下过单了"}
    await asyncio.sleep(0.05)        # 模拟查完之后、插入之前的其他业务逻辑（校验库存、算价格……）
    cur = db.execute("INSERT INTO orders_naive(request_id, user_id, product_id, amount) VALUES (?, ?, ?, ?)",
                     (idempotency_key, body.userId, body.productId, body.amount))
    return {"orderId": cur.lastrowid, "duplicate": False, "message": "下单成功（没做幂等）"}


@app.post("/orders")
async def create_order(body: OrderRequest, idempotency_key: str = Header(...)):
    """✅ 幂等键 + 唯一索引：直接插入，靠数据库的唯一索引拦住重复；重复时把第一次的结果原样返回"""
    await asyncio.sleep(0.05)        # 和上面一样的「其他业务逻辑」，证明慢也不怕
    try:
        order_id = insert_order(idempotency_key, body)
    except sqlite3.IntegrityError:   # 唯一索引冲突 = 这个幂等键已经处理过了
        row = db.execute("SELECT id FROM orders WHERE request_id = ?", (idempotency_key,)).fetchone()
        return {"orderId": row["id"], "duplicate": True, "message": "重复请求：返回第一次的结果，没有重复下单"}
    return JSONResponse({"orderId": order_id, "duplicate": False, "message": "下单成功"}, status_code=201)


@app.get("/orders/count")
async def order_count():
    n1 = db.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
    n2 = db.execute("SELECT COUNT(*) FROM orders_naive").fetchone()[0]
    return {"orders": n1, "naiveOrders": n2}


# ---------------------------------------------------------------------------
# 2. Token 机制：先领令牌，提交时「删除成功」才算数
# ---------------------------------------------------------------------------
@app.post("/tokens")
async def issue_token():
    """进入下单页（或打开表单）时调用：发一个一次性令牌，存进 Redis，5 分钟有效"""
    token = uuid.uuid4().hex
    await r.set(f"order-token:{token}", "1", ex=TOKEN_TTL_SECONDS)
    return {"token": token}


@app.post("/orders/submit")
async def submit_order(body: OrderRequest, x_order_token: str = Header(...)):
    # DEL 是原子的：同一个令牌，并发再多，也只有一个请求能删成功（返回 1），其余都返回 0
    deleted = await r.delete(f"order-token:{x_order_token}")
    if deleted == 0:
        return JSONResponse({"message": "重复提交或令牌已过期，请刷新页面重试"}, status_code=409)
    await asyncio.sleep(0.05)        # 下单的业务逻辑
    order_id = insert_order(None, body)
    return JSONResponse({"orderId": order_id, "message": "下单成功"}, status_code=201)


# ---------------------------------------------------------------------------
# 3. 状态机防重：UPDATE ... WHERE status = '旧状态'
# ---------------------------------------------------------------------------
def get_status(order_id: int) -> str:
    row = db.execute("SELECT status FROM orders WHERE id = ?", (order_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "订单不存在")
    return row["status"]


@app.post("/orders/{order_id}/pay")
async def pay(order_id: int):
    """支付回调可能来好几次（支付平台没收到我们的应答就会重发）。只有 CREATED → PAID 这一次真正生效"""
    get_status(order_id)
    await asyncio.sleep(0.05)        # 模拟校验支付结果
    changed = db.execute("UPDATE orders SET status = 'PAID' WHERE id = ? AND status = 'CREATED'",
                         (order_id,)).rowcount
    if changed == 1:
        # 只有真正改了状态的这一次，才去做后续动作：发货通知、加积分……
        return {"orderId": order_id, "status": "PAID", "firstTime": True, "message": "支付成功"}
    status = get_status(order_id)
    if status == "PAID":
        return {"orderId": order_id, "status": "PAID", "firstTime": False,
                "message": "这个订单已经支付过了，直接返回成功（幂等）"}
    return JSONResponse({"orderId": order_id, "status": status, "message": f"订单状态是 {status}，不能支付"},
                        status_code=409)


@app.post("/orders/{order_id}/cancel")
async def cancel(order_id: int):
    get_status(order_id)
    changed = db.execute("UPDATE orders SET status = 'CANCELLED' WHERE id = ? AND status = 'CREATED'",
                         (order_id,)).rowcount
    status = get_status(order_id)
    if changed == 1 or status == "CANCELLED":
        return {"orderId": order_id, "status": "CANCELLED", "message": "订单已取消"}
    return JSONResponse({"orderId": order_id, "status": status, "message": f"订单状态是 {status}，不能取消"},
                        status_code=409)


# ---------------------------------------------------------------------------
# 4. 消息消费去重：「记录消息 id」和「加积分」放在同一个事务里
# ---------------------------------------------------------------------------
@app.post("/mq/points")
async def consume_points(msg: PointsMessage, dedup: bool = True):
    """
    模拟消费「下单成功，给用户加积分」这条消息。Kafka / RocketMQ 都是「至少投递一次」，同一条消息可能来好几次。
    dedup=false 时不做去重，用来对比。
    """
    if not dedup:
        add_points(msg.userId, msg.points)
        return {"processed": True, "totalPoints": points_of(msg.userId), "message": "没做去重，积分又加了一次"}
    try:
        db.execute("BEGIN")
        # 先插入消费记录：如果这条消息处理过，主键冲突，直接跳到 except
        db.execute("INSERT INTO consumed_message(message_id) VALUES (?)", (msg.messageId,))
        add_points(msg.userId, msg.points)
        db.execute("COMMIT")          # 两件事一起提交：要么都做了，要么都没做
    except sqlite3.IntegrityError:
        db.execute("ROLLBACK")
        return {"processed": False, "totalPoints": points_of(msg.userId),
                "message": "这条消息已经处理过了，跳过（但要正常确认，不然会一直重投）"}
    return {"processed": True, "totalPoints": points_of(msg.userId), "message": "积分已增加"}


def add_points(user_id: int, points: int) -> None:
    db.execute("INSERT INTO user_points(user_id, points) VALUES (?, ?) "
               "ON CONFLICT(user_id) DO UPDATE SET points = points + excluded.points", (user_id, points))


def points_of(user_id: int) -> int:
    row = db.execute("SELECT points FROM user_points WHERE user_id = ?", (user_id,)).fetchone()
    return row["points"] if row else 0


@app.get("/users/{user_id}/points")
async def get_points(user_id: int):
    return {"userId": user_id, "points": points_of(user_id)}


@app.post("/reset")
async def reset():
    """清空所有数据，方便反复演示"""
    init_db()
    async for key in r.scan_iter("order-token:*"):
        await r.delete(key)
    return {"message": "已清空"}
