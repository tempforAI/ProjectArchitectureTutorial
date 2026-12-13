"""
领域层：值对象、实体、聚合根、领域事件、领域服务、仓储接口。
这一层只依赖 Python 标准库，不认识数据库、不认识 Web 框架。
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Protocol


class DomainError(Exception):
    """违反业务规则（不变量）时抛出，用业务语言描述问题"""


# ============================================================ 值对象

@dataclass(frozen=True)
class Money:
    """
    值对象：金额。frozen=True 让它不可变，dataclass 自动按值比较。
    用 int 存「分」，避免浮点误差。
    """
    cents: int
    currency: str = "CNY"

    def __post_init__(self) -> None:
        if self.cents < 0:
            raise DomainError(f"金额不能为负数：{self.cents}")

    @staticmethod
    def zero() -> "Money":
        return Money(0)

    def _same(self, other: "Money") -> None:
        if self.currency != other.currency:
            raise DomainError(f"币种不一致：{self.currency} 和 {other.currency}")

    def __add__(self, other: "Money") -> "Money":
        self._same(other)
        return Money(self.cents + other.cents, self.currency)

    def __sub__(self, other: "Money") -> "Money":
        self._same(other)
        return Money(self.cents - other.cents, self.currency)   # 为负会在构造时被拒绝

    def times(self, quantity: int) -> "Money":
        return Money(self.cents * quantity, self.currency)

    def percent(self, p: int) -> "Money":
        """按百分比打折，四舍五入到分（和 Java 的 Math.round 一致，0.5 向上）"""
        return Money((self.cents * p * 2 + 100) // 200, self.currency)

    def __gt__(self, other: "Money") -> bool:
        self._same(other)
        return self.cents > other.cents

    def __str__(self) -> str:
        return f"{self.currency} {self.cents // 100}.{self.cents % 100:02d}"


@dataclass(frozen=True)
class OrderId:
    value: str

    @staticmethod
    def next() -> "OrderId":
        return OrderId("O-" + uuid.uuid4().hex[:8])

    def __str__(self) -> str:
        return self.value


@dataclass(frozen=True)
class CustomerId:
    value: str

    def __str__(self) -> str:
        return self.value


@dataclass(frozen=True)
class ProductId:
    value: str


# ============================================================ 领域事件（过去时命名）

@dataclass(frozen=True)
class OrderPlaced:
    order_id: OrderId
    customer_id: CustomerId
    payable: Money
    item_count: int


@dataclass(frozen=True)
class OrderPaid:
    order_id: OrderId
    amount: Money


@dataclass(frozen=True)
class OrderCancelled:
    order_id: OrderId
    reason: str
    refund_needed: bool


DomainEvent = OrderPlaced | OrderPaid | OrderCancelled


# ============================================================ 实体：订单行

class OrderLine:
    """聚合内部的实体。约定只由 Order 修改它（Python 没有包级可见性，靠下划线约定）。"""
    MAX_QUANTITY = 99

    def __init__(self, product_id: ProductId, name: str, unit_price: Money, quantity: int) -> None:
        self.product_id = product_id
        self.product_name = name
        self.unit_price = unit_price          # 下单时的价格快照
        self._quantity = 0
        self._change_quantity(quantity)

    def _change_quantity(self, quantity: int) -> None:
        if not 1 <= quantity <= self.MAX_QUANTITY:
            raise DomainError(f"单个商品数量必须在 1 到 {self.MAX_QUANTITY} 之间：{quantity}")
        self._quantity = quantity

    @property
    def quantity(self) -> int:               # 只读属性：外面能看，不能直接改
        return self._quantity

    @property
    def subtotal(self) -> Money:
        return self.unit_price.times(self._quantity)


# ============================================================ 聚合根：订单

class OrderStatus(Enum):
    DRAFT = "草稿"
    PLACED = "已下单"
    PAID = "已支付"
    CANCELLED = "已取消"


class Order:
    """
    聚合根。守住的不变量和 Java 版一样：
      1. 最多 20 种商品，同一商品合并成一行；2. 每行 1 到 99 件；
      3. 下单时至少一行，应付不超过 5 万元；4. 优惠不超过总额；
      5. 只有草稿能改商品，只有已下单能支付且金额必须一致；6. 已支付取消要退款，不能重复取消。
    """
    MAX_LINES = 20
    MAX_PAYABLE = Money(5_000_000)

    def __init__(self, order_id: OrderId, customer_id: CustomerId) -> None:
        self.id = order_id
        self.customer_id = customer_id
        self._lines: dict[ProductId, OrderLine] = {}
        self._discount = Money.zero()
        self._status = OrderStatus.DRAFT
        self._events: list[DomainEvent] = []

    @classmethod
    def draft(cls, customer_id: CustomerId) -> "Order":
        return cls(OrderId.next(), customer_id)

    # ---------------- 改商品
    def add_item(self, product_id: ProductId, name: str, unit_price: Money, quantity: int) -> None:
        self._must_be(OrderStatus.DRAFT, "只有草稿订单能修改商品")
        existing = self._lines.get(product_id)
        if existing:
            existing._change_quantity(existing.quantity + quantity)   # 同一商品合并
            return
        if len(self._lines) >= self.MAX_LINES:
            raise DomainError(f"一个订单最多 {self.MAX_LINES} 种商品")
        self._lines[product_id] = OrderLine(product_id, name, unit_price, quantity)

    def change_quantity(self, product_id: ProductId, quantity: int) -> None:
        self._must_be(OrderStatus.DRAFT, "只有草稿订单能修改商品")
        self._line(product_id)._change_quantity(quantity)
        self._clamp_discount()

    def remove_item(self, product_id: ProductId) -> None:
        self._must_be(OrderStatus.DRAFT, "只有草稿订单能修改商品")
        del self._lines[self._line(product_id).product_id]
        self._clamp_discount()

    def apply_discount(self, discount: Money) -> None:
        self._must_be(OrderStatus.DRAFT, "只有草稿订单能使用优惠")
        if discount > self.total:
            raise DomainError(f"优惠 {discount} 不能超过商品总额 {self.total}")
        self._discount = discount

    # ---------------- 状态变化
    def place(self) -> None:
        self._must_be(OrderStatus.DRAFT, "订单已经提交过了")
        if not self._lines:
            raise DomainError("订单里至少要有一件商品")
        if self.payable > self.MAX_PAYABLE:
            raise DomainError(f"单笔订单不能超过 {self.MAX_PAYABLE}，请拆单")
        self._status = OrderStatus.PLACED
        self._events.append(OrderPlaced(self.id, self.customer_id, self.payable, self.item_count))

    def pay(self, amount: Money) -> None:
        self._must_be(OrderStatus.PLACED, f"订单当前状态是「{self._status.value}」，不能支付")
        if amount != self.payable:
            raise DomainError(f"支付金额 {amount} 与应付金额 {self.payable} 不一致")
        self._status = OrderStatus.PAID
        self._events.append(OrderPaid(self.id, amount))

    def cancel(self, reason: str) -> None:
        if self._status is OrderStatus.CANCELLED:
            raise DomainError("订单已经取消了")
        refund = self._status is OrderStatus.PAID
        self._status = OrderStatus.CANCELLED
        self._events.append(OrderCancelled(self.id, reason, refund))

    # ---------------- 查询
    @property
    def total(self) -> Money:
        return sum((l.subtotal for l in self._lines.values()), Money.zero())

    @property
    def payable(self) -> Money:
        return self.total - self._discount

    @property
    def discount(self) -> Money:
        return self._discount

    @property
    def item_count(self) -> int:
        return sum(l.quantity for l in self._lines.values())

    @property
    def status(self) -> OrderStatus:
        return self._status

    @property
    def lines(self) -> tuple[OrderLine, ...]:
        """返回元组：外面拿到的是只读快照，改不了订单里的行"""
        return tuple(self._lines.values())

    def pull_events(self) -> list[DomainEvent]:
        out, self._events = self._events, []
        return out

    # ---------------- 内部
    def _line(self, product_id: ProductId) -> OrderLine:
        if product_id not in self._lines:
            raise DomainError(f"订单里没有这个商品：{product_id.value}")
        return self._lines[product_id]

    def _clamp_discount(self) -> None:
        if self._discount > self.total:
            self._discount = self.total

    def _must_be(self, expected: OrderStatus, message: str) -> None:
        if self._status is not expected:
            raise DomainError(message)


# ============================================================ 另一个聚合：顾客

class Level(Enum):
    NORMAL = 100
    SILVER = 98
    GOLD = 95


@dataclass(frozen=True)
class Customer:
    id: CustomerId
    name: str
    level: Level


# ============================================================ 领域服务

class PricingService:
    """会员优惠需要「订单」和「顾客」两个聚合的信息，放进哪个都不自然，所以放在领域服务里。"""
    MEMBER_THRESHOLD = Money(19900)

    def member_discount(self, order: Order, customer: Customer) -> Money:
        total = order.total
        if customer.level is Level.NORMAL or self.MEMBER_THRESHOLD > total:
            return Money.zero()
        return total - total.percent(customer.level.value)


# ============================================================ 仓储接口（一次存取一整个聚合）

class OrderRepository(Protocol):
    def save(self, order: Order) -> None: ...

    def find_by_id(self, order_id: OrderId) -> Order | None: ...


class CustomerRepository(Protocol):
    def find_by_id(self, customer_id: CustomerId) -> Customer | None: ...
