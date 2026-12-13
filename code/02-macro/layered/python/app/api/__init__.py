"""
表现层：只做三件事
  1. 把 HTTP 请求（JSON）翻译成业务层能懂的参数
  2. 调用业务层
  3. 把结果或错误翻译回 HTTP 响应
这里没有一行业务规则，也绝不 import repositories（import-linter 会检查这一点）。
"""
from __future__ import annotations

from dataclasses import asdict

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from app.domain import BusinessError
from app.services import AdminService, Item, NotificationService, OrderService, ProductService

router = APIRouter()


class ItemDto(BaseModel):
    """HTTP 请求体（DTO）：它的形状由「前端怎么传」决定，可以和业务层的参数不一样"""
    productId: int
    quantity: int


class PlaceOrderRequest(BaseModel):
    userId: str
    items: list[ItemDto] = []


# 业务对象由 main.py 创建好放在 app.state 里，这里只是取出来用（api 层不负责「组装」）
def _orders(request: Request) -> OrderService:
    return request.app.state.order_service


@router.get("/products")
def list_products(request: Request):
    products: ProductService = request.app.state.product_service
    return products.list_with_stock()


@router.post("/orders")
def place_order(req: PlaceOrderRequest, request: Request):
    print("[api] POST /orders 收到请求")
    order = _orders(request).place_order(req.userId, [Item(i.productId, i.quantity) for i in req.items])
    print(f"[api] 返回 200，订单 {order.id}")
    return asdict(order)


@router.get("/orders/{order_id}")
def get_order(order_id: int, request: Request):
    return asdict(_orders(request).get_order(order_id))


@router.get("/notifications")
def notifications(request: Request):
    svc: NotificationService = request.app.state.notification_service
    return svc.sent


@router.post("/admin/reset")
def reset(request: Request):
    admin: AdminService = request.app.state.admin_service
    admin.reset()
    return {"message": "数据已重置"}


_STATUS = {BusinessError.NOT_FOUND: 404, BusinessError.INVALID: 400, BusinessError.CONFLICT: 409}


async def on_business_error(_: Request, e: BusinessError) -> JSONResponse:
    """把业务错误翻译成 HTTP 状态码：这是表现层的职责"""
    status = _STATUS[e.kind]
    print(f"[api] 返回 {status}：{e.message}")
    return JSONResponse(status_code=status, content={"error": e.message})
