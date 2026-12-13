"""
入站适配器：把 HTTP 请求翻译成对用例的调用，再把结果和业务异常翻译回 HTTP。
FastAPI 只出现在这个文件和 main.py 里。
"""
from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from shop.application import Item, PlaceOrderService, QueryService
from shop.domain import DomainError, Kind, Order

STATUS = {Kind.NOT_FOUND: 404, Kind.CONFLICT: 409, Kind.INVALID: 400}


class ItemDto(BaseModel):
    productId: int
    quantity: int


class PlaceOrderRequest(BaseModel):
    userId: str
    items: list[ItemDto] = []


def to_json(o: Order) -> dict:
    return {"id": o.id, "userId": o.user_id,
            "lines": [{"productId": l.product_id, "name": l.name, "price": l.price, "quantity": l.quantity}
                      for l in o.lines],
            "amount": o.amount, "discount": o.discount, "total": o.total, "status": o.status}


def create_router(place_order: PlaceOrderService, queries: QueryService) -> APIRouter:
    router = APIRouter()

    @router.get("/products")
    def products():
        return [p.__dict__ for p in queries.list_products()]

    @router.post("/orders")
    def create(req: PlaceOrderRequest):
        items = [Item(i.productId, i.quantity) for i in req.items]
        return to_json(place_order.place_order(req.userId, items))

    @router.get("/orders/{order_id}")
    def get(order_id: int):
        return to_json(queries.get_order(order_id))

    return router


async def domain_error_handler(_request: Request, exc: DomainError) -> JSONResponse:
    return JSONResponse(status_code=STATUS[exc.kind], content={"error": str(exc)})
