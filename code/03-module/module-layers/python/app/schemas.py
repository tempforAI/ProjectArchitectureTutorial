"""web 层的 DTO：只描述接口收发什么 JSON，只做格式校验。

格式校验 = 不查库、不看别的字段就能判断：非空、范围、长度。
「同款合并后超过 99」「总额超过 5 万」要算一算才知道，归 domain.Order 管。
"""
from __future__ import annotations

from pydantic import BaseModel, Field

from .domain import Order


class ItemIn(BaseModel):
    sku: str = Field(min_length=1, description="商品编号")
    quantity: int = Field(ge=1, le=99, description="单行数量 1~99")


class PlaceOrderRequest(BaseModel):
    items: list[ItemIn] = Field(min_length=1, max_length=20)


class LineOut(BaseModel):
    sku: str
    name: str
    quantity: int
    subtotal_cents: int


class OrderResponse(BaseModel):
    """响应 DTO：决定前端看到什么。不直接返回 Order，免得内部字段变成接口契约。"""

    id: int
    status: str
    total_cents: int
    total: str
    lines: list[LineOut]

    @classmethod
    def from_order(cls, order: Order) -> "OrderResponse":
        return cls(
            id=order.id or 0,
            status=order.status.value,
            total_cents=order.total_cents,
            total=yuan(order.total_cents),
            lines=[LineOut(sku=l.sku, name=l.name, quantity=l.quantity,
                           subtotal_cents=l.subtotal_cents) for l in order.lines],
        )


class ErrorResponse(BaseModel):
    code: str
    message: str
    fields: list[str] = []


def yuan(cents: int) -> str:
    return f"{cents // 100}.{cents % 100:02d}"
