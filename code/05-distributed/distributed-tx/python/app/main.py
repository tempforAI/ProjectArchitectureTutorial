"""
分布式事务范例（Python / FastAPI 版）

对应正文：chapters/05-distributed/04-distributed-transactions.md

- 本地消息表 + Kafka 投递 + 消费者去重：app/outbox.py
- 编排式 Saga + 补偿：app/saga.py
- TCC、两阶段提交（2PC）的骨架：../skeletons/
"""
from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from . import outbox, saga
from .db import init_all

init_all()


@asynccontextmanager
async def lifespan(_: FastAPI):
    tasks = await outbox.start_kafka()
    yield
    for t in tasks:
        t.cancel()
    await asyncio.gather(*tasks, return_exceptions=True)
    await outbox.producer.stop()


app = FastAPI(title="分布式事务范例（Python）", lifespan=lifespan)


class OrderRequest(BaseModel):
    userId: int
    amount: int


class SagaRequest(BaseModel):
    userId: int = 1
    productId: int = 100
    quantity: int = 1
    amount: int = 100
    failAt: Literal["none", "inventory", "payment", "payment_timeout", "shipping"] = "none"


# ------------------------------------------------------------------ 本地消息表
@app.post("/naive/orders")
async def naive_order(body: OrderRequest, failSend: bool = False):
    try:
        return await outbox.create_order_naive(body.userId, body.amount, failSend)
    except outbox.SendFailed as e:
        return JSONResponse({"message": str(e)}, status_code=500)


@app.post("/outbox/orders", status_code=201)
async def outbox_order(body: OrderRequest):
    return outbox.create_order_outbox(body.userId, body.amount)


@app.post("/admin/relay")
async def set_relay_mode(mode: Literal["ok", "fail", "duplicate"]):
    """切换投递任务的故障模式：ok 正常；fail 发不出去（Kafka 挂了）；duplicate 发出去了但没来得及标记，只发生一次"""
    outbox.relay_mode = mode
    return {"relayMode": mode}


@app.get("/outbox/state")
async def outbox_state():
    return outbox.outbox_state()


# ------------------------------------------------------------------ Saga
@app.post("/saga/orders")
async def saga_order(body: SagaRequest):
    return saga.run_saga(body.userId, body.productId, body.quantity, body.amount, body.failAt)


@app.get("/saga/state")
async def saga_state():
    return saga.saga_state()


@app.post("/reset")
async def reset():
    init_all()
    outbox.relay_mode = "ok"
    outbox.stats["duplicatesSkipped"] = 0
    return {"message": "已清空"}
