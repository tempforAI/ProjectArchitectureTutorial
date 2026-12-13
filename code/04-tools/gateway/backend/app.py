"""
模拟的后端微服务（商品服务 / 订单服务共用这一份代码）

对应正文：chapters/04-tools/07-nginx-gateway.md

为什么只写一份：本节的主角是「入口层」（Nginx 和网关），后端服务只需要能回答
「我是谁、我收到了什么」，好让你看清请求经过入口层之后变成了什么样子。
所以这里用环境变量决定它扮演哪个服务、是第几个实例：

    SERVICE_NAME=product-service INSTANCE_ID=product-1 PORT=9001 python app.py
    SERVICE_NAME=order-service   INSTANCE_ID=order-1   PORT=9101 python app.py

每个响应里都带上 served_by（哪个实例处理的）和 seen_headers（网关传过来的关键请求头），
你可以直接看到：负载均衡有没有生效、网关有没有把 Authorization 换成 X-User-Id。
"""
from __future__ import annotations

import os
import time

import uvicorn
from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel

SERVICE_NAME = os.getenv("SERVICE_NAME", "product-service")
INSTANCE_ID = os.getenv("INSTANCE_ID", "product-1")
PORT = int(os.getenv("PORT", "9000"))

app = FastAPI(title=f"{SERVICE_NAME} ({INSTANCE_ID})")

# 只关心这几个请求头：它们是入口层（Nginx / 网关）加上或去掉的
INTERESTING = ["x-user-id", "x-request-id", "x-forwarded-for", "x-real-ip", "authorization"]


def seen(request: Request) -> dict:
    """把收到的关键请求头原样返回，方便观察网关做了什么"""
    return {h: request.headers.get(h) for h in INTERESTING if request.headers.get(h) is not None}


def meta(request: Request) -> dict:
    return {"service": SERVICE_NAME, "served_by": INSTANCE_ID, "seen_headers": seen(request)}


@app.get("/health")
def health():
    return {"status": "UP", "instance": INSTANCE_ID}


# ---------------------------------------------------------------------------
# 商品服务：谁都能看商品，不需要登录
# ---------------------------------------------------------------------------
PRODUCTS = {1: {"id": 1, "name": "机械键盘", "price": 299.0},
            2: {"id": 2, "name": "无线鼠标", "price": 99.0},
            3: {"id": 3, "name": "显示器支架", "price": 159.0}}

if SERVICE_NAME == "product-service":
    @app.get("/products/{pid}")
    def get_product(pid: int, request: Request):
        if pid not in PRODUCTS:
            raise HTTPException(404, "商品不存在")
        return {**PRODUCTS[pid], **meta(request)}


# ---------------------------------------------------------------------------
# 订单服务：必须知道「是谁」在下单
# 注意：订单服务自己不校验 token，它信任网关传来的 X-User-Id。
# 这正是网关的价值：鉴权在入口统一做一次，后面每个服务都不用重复写。
# （前提是后端服务不能被外网直接访问，只能经过网关，否则别人可以伪造 X-User-Id。）
# ---------------------------------------------------------------------------
class OrderIn(BaseModel):
    product_id: int
    quantity: int = 1


ORDERS: list[dict] = []

if SERVICE_NAME == "order-service":
    def current_user(request: Request) -> str:
        uid = request.headers.get("x-user-id")
        if not uid:
            raise HTTPException(401, "缺少 X-User-Id：请求没有经过网关")
        return uid

    @app.get("/orders")
    def my_orders(request: Request):
        uid = current_user(request)
        return {"orders": [o for o in ORDERS if o["user_id"] == uid], **meta(request)}

    @app.post("/orders")
    def create_order(body: OrderIn, request: Request):
        uid = current_user(request)
        order = {"order_id": len(ORDERS) + 1, "user_id": uid, "product_id": body.product_id,
                 "quantity": body.quantity, "created_at": int(time.time())}
        ORDERS.append(order)
        return {"order": order, **meta(request)}


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=PORT, log_level="warning")
