"""领域层：只用标准库，不 import fastapi、pydantic、sqlite3。

这一层能不能单独测试，是检验分层有没有做对的最简单办法。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Protocol

MAX_LINES = 20
MAX_QUANTITY_PER_LINE = 99
MAX_TOTAL_CENTS = 5_000_000  # 5 万元


class DomainError(Exception):
    """业务规则被违反。code 稳定不变，web 层据此转成 422。"""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass(frozen=True)
class Product:
    sku: str
    name: str
    price_cents: int


@dataclass(frozen=True)
class OrderLine:
    sku: str
    name: str
    unit_price_cents: int
    quantity: int

    @property
    def subtotal_cents(self) -> int:
        return self.unit_price_cents * self.quantity


class Status(str, Enum):
    DRAFT = "DRAFT"
    PLACED = "PLACED"


@dataclass
class Order:
    """充血模型：数据和规则住在一起。

    不变量：同款合并后单行不超过 99；最多 20 行；总额不超过 5 万；提交时至少一行。
    外部只读 lines（返回元组），改动只能走 add_line / place。
    """

    id: int | None = None
    status: Status = Status.DRAFT
    _lines: list[OrderLine] = field(default_factory=list)

    @classmethod
    def restore(cls, order_id: int, status: Status, lines: list[OrderLine]) -> "Order":
        # 从数据库还原，不重新跑规则：存进去时已经校验过
        return cls(id=order_id, status=status, _lines=list(lines))

    @property
    def lines(self) -> tuple[OrderLine, ...]:
        return tuple(self._lines)

    @property
    def total_cents(self) -> int:
        return sum(line.subtotal_cents for line in self._lines)

    def add_line(self, product: Product, quantity: int) -> None:
        if self.status is not Status.DRAFT:
            raise DomainError("ORDER_NOT_EDITABLE", "订单已提交，不能再加商品")
        if quantity <= 0:
            # web 层已经挡过，这里再挡一次：领域对象不假设调用方守规矩
            raise DomainError("INVALID_QUANTITY", "数量必须大于 0")
        new_lines = list(self._lines)
        for i, old in enumerate(new_lines):
            if old.sku == product.sku:
                merged = old.quantity + quantity
                self._check_line_quantity(product.sku, merged)
                new_lines[i] = OrderLine(old.sku, old.name, old.unit_price_cents, merged)
                break
        else:
            if len(new_lines) >= MAX_LINES:
                raise DomainError("TOO_MANY_LINES", f"一张订单最多 {MAX_LINES} 种商品")
            self._check_line_quantity(product.sku, quantity)
            new_lines.append(OrderLine(product.sku, product.name, product.price_cents, quantity))
        if sum(line.subtotal_cents for line in new_lines) > MAX_TOTAL_CENTS:
            raise DomainError("TOTAL_LIMIT", "单笔订单不能超过 5 万元，请拆单")
        # 所有检查都过了才替换：失败时订单保持原样
        self._lines = new_lines

    def place(self) -> None:
        if not self._lines:
            raise DomainError("EMPTY_ORDER", "订单里至少要有一件商品")
        if self.status is not Status.DRAFT:
            raise DomainError("ORDER_NOT_EDITABLE", "订单已经提交过了")
        self.status = Status.PLACED

    @staticmethod
    def _check_line_quantity(sku: str, quantity: int) -> None:
        if quantity > MAX_QUANTITY_PER_LINE:
            raise DomainError(
                "LINE_QUANTITY_LIMIT",
                f"{sku} 合并后数量 {quantity} 超过单行上限 {MAX_QUANTITY_PER_LINE}",
            )


class ProductRepository(Protocol):
    """仓储接口写在领域层，实现在 infrastructure.py。"""

    def find_by_sku(self, sku: str) -> Product | None: ...

    def deduct_stock(self, sku: str, quantity: int) -> bool: ...


class OrderRepository(Protocol):
    def save(self, order: Order) -> None: ...

    def find_by_id(self, order_id: int) -> Order | None: ...
