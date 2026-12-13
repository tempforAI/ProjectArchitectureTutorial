"""
领域层：业务规则住在这里。只用 Python 标准库：不 import fastapi，不 import sqlite3。
所以这些规则可以在毫秒级的单元测试里验证，也可以被任何入口（HTTP、命令行、定时任务）复用。
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from enum import Enum

THRESHOLD, DISCOUNT = 300, 30          # 满 300 减 30


class Kind(Enum):
    NOT_FOUND = "NOT_FOUND"
    INVALID = "INVALID"
    CONFLICT = "CONFLICT"


class DomainError(Exception):
    """业务异常：只说「是哪一类问题」，翻译成 HTTP 状态码是 Web 适配器的事"""

    def __init__(self, kind: Kind, message: str):
        super().__init__(message)
        self.kind = kind


@dataclass(frozen=True)
class Product:
    id: int
    name: str
    price: int


@dataclass(frozen=True)
class OrderLine:
    product_id: int
    name: str
    price: int
    quantity: int

    @property
    def subtotal(self) -> int:
        return self.price * self.quantity


@dataclass(frozen=True)
class Order:
    id: int | None
    user_id: str
    lines: tuple[OrderLine, ...]
    amount: int
    discount: int
    total: int
    status: str = "CREATED"

    @staticmethod
    def place(user_id: str, lines: list[OrderLine]) -> "Order":
        """创建新订单（还没有 id，保存以后由仓储分配）"""
        if not lines:
            raise DomainError(Kind.INVALID, "购物车是空的")
        amount = sum(l.subtotal for l in lines)
        discount = DISCOUNT if amount >= THRESHOLD else 0
        return Order(None, user_id, tuple(lines), amount, discount, amount - discount)

    def with_id(self, new_id: int) -> "Order":
        return replace(self, id=new_id)
