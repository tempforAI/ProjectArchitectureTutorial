"""各层共用的业务对象：商品、订单行、订单，以及业务异常。它不依赖任何其他层。"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Product:
    id: int
    name: str
    price: int          # 价格用整数「元」让例子简单，真实项目请用「分」或 Decimal


@dataclass(frozen=True)
class OrderLine:
    productId: int
    name: str
    price: int
    quantity: int

    @property
    def subtotal(self) -> int:
        return self.price * self.quantity


@dataclass
class Order:
    id: int
    userId: str
    lines: list[OrderLine]
    amount: int
    discount: int
    total: int
    status: str = "CREATED"


class BusinessError(Exception):
    """
    业务异常。注意它不认识 HTTP 状态码，只说「是哪一类错误」：
    业务层不应该知道自己是被 HTTP 调用的，还是被定时任务、消息队列调用的。
    把「错误类型 → HTTP 状态码」的翻译交给 api 层去做。
    """
    NOT_FOUND, INVALID, CONFLICT = "NOT_FOUND", "INVALID", "CONFLICT"

    def __init__(self, kind: str, message: str):
        super().__init__(message)
        self.kind, self.message = kind, message


