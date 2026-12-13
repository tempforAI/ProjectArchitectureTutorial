"""web 层：路由 + 异常转状态码。没有业务 if，没有 SQL，没有事务。"""
from __future__ import annotations

import sqlite3
from typing import Iterator

from fastapi import APIRouter, Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from .anemic import place_order_anemic
from .application import OrderApplicationService, OrderNotFound, PlaceOrderItem
from .domain import DomainError
from .infrastructure import connect
from .schemas import ErrorResponse, OrderResponse, PlaceOrderRequest

router = APIRouter()

# pydantic 默认的英文报错翻成中文，和 Java 版保持一致
_MESSAGES = {
    "greater_than_equal": "数量至少为 1",
    "less_than_equal": "单行数量最多 99",
    "string_too_short": "sku 不能为空",
    "too_short": "至少选一件商品",
    "too_long": "一次最多 20 行",
    "missing": "必填",
}


def get_conn(request: Request) -> Iterator[sqlite3.Connection]:
    """一个请求一条连接，请求结束就关。连接从哪来是基础设施的事，路由只管拿来用。"""
    conn = connect(request.app.state.db_path)
    try:
        yield conn
    finally:
        conn.close()


@router.post("/api/orders", status_code=201, response_model=OrderResponse)
def place_order(req: PlaceOrderRequest, conn: sqlite3.Connection = Depends(get_conn)):
    # 把 DTO 翻译成应用层的入参，再把领域对象翻译成响应 DTO
    items = [PlaceOrderItem(i.sku, i.quantity) for i in req.items]
    order = OrderApplicationService(conn).place_order(items)
    return OrderResponse.from_order(order)


@router.get("/api/orders/{order_id}", response_model=OrderResponse)
def get_order(order_id: int, conn: sqlite3.Connection = Depends(get_conn)):
    return OrderResponse.from_order(OrderApplicationService(conn).get_order(order_id))


@router.post("/api/anemic/orders", status_code=201, response_model=OrderResponse)
def place_order_anemic_route(req: PlaceOrderRequest, conn: sqlite3.Connection = Depends(get_conn)):
    return place_order_anemic(conn, req)


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(RequestValidationError)
    async def invalid(_: Request, exc: RequestValidationError) -> JSONResponse:
        # FastAPI 默认对格式错误回 422；这里改成 400，把 422 留给「格式对但业务不允许」
        fields = sorted(
            ".".join(str(p) for p in err["loc"][1:]) + ": " + _MESSAGES.get(err["type"], err["msg"])
            for err in exc.errors()
        )
        body = ErrorResponse(code="INVALID_REQUEST", message="请求格式不对", fields=fields)
        return JSONResponse(status_code=400, content=body.model_dump())

    @app.exception_handler(DomainError)
    async def domain(_: Request, exc: DomainError) -> JSONResponse:
        body = ErrorResponse(code=exc.code, message=exc.message)
        return JSONResponse(status_code=422, content=body.model_dump())

    @app.exception_handler(OrderNotFound)
    async def not_found(_: Request, exc: OrderNotFound) -> JSONResponse:
        body = ErrorResponse(code="ORDER_NOT_FOUND", message=str(exc))
        return JSONResponse(status_code=404, content=body.model_dump())
