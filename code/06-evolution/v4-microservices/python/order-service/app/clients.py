"""
调另外两个服务。v1 到 v3 里这是方法调用，现在是 HTTP 请求：会慢、会超时、对方会挂。
每次调用都设超时：连接 0.3 秒，总共 2 秒。不设超时，对方一卡住，我们的线程就全被拖住（6.5 节专门讲）。
"""
from __future__ import annotations

import os
from decimal import Decimal

import httpx

from .errors import ApiError

PRODUCT_URL = os.getenv("PRODUCT_URL", "http://localhost:8001")
INVENTORY_URL = os.getenv("INVENTORY_URL", "http://localhost:8003")
_timeout = httpx.Timeout(2.0, connect=0.3)
_product = httpx.Client(base_url=PRODUCT_URL, timeout=_timeout)
_inventory = httpx.Client(base_url=INVENTORY_URL, timeout=_timeout)


class RemoteCallError(Exception):
    """调用别的服务失败：连不上、超时、对方返回 5xx。和「对方明确说不行」（4xx）要分开处理"""


def get_product(product_id: int) -> dict:
    try:
        r = _product.get(f"/products/{product_id}", params={"withStock": "false"})
    except httpx.HTTPError as e:
        raise RemoteCallError("商品服务暂时不可用") from e
    if r.status_code == 404:
        raise ApiError(404, "商品不存在")
    if r.status_code >= 400:
        raise RemoteCallError("商品服务暂时不可用")
    b = r.json()
    return {"id": b["id"], "name": b["name"], "price": Decimal(str(b["price"]))}


def deduct_stock(order_id: int, product_id: int, quantity: int) -> None:
    try:
        r = _inventory.post("/inventory/deduct", json={"orderId": order_id, "productId": product_id,
                                                       "quantity": quantity})
    except httpx.HTTPError as e:
        raise RemoteCallError("库存服务暂时不可用") from e
    if r.status_code == 409:
        # 对方明确说「不行」（库存不足、订单已取消）：业务失败，不是故障
        raise ApiError(409, r.json().get("error", "库存不足"))
    if r.status_code >= 400:
        raise RemoteCallError("库存服务暂时不可用")


def release_stock(order_id: int, product_id: int, quantity: int) -> str:
    """补偿：把这个订单扣掉的库存还回去。失败了也只能记日志、交给对账任务，所以这里不往外抛"""
    try:
        r = _inventory.post("/inventory/release", json={"orderId": order_id, "productId": product_id,
                                                        "quantity": quantity})
        r.raise_for_status()
        return r.json()["result"]
    except httpx.HTTPError:
        return "FAILED（需要对账任务兜底）"
