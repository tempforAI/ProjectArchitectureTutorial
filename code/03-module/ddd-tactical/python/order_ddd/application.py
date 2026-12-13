"""
应用层：一个用例一个方法，只做编排（取出聚合 → 调业务方法 → 保存 → 发布事件），自己不写业务规则。
事务边界也在这一层：一个用例一个事务，一个事务只改一个聚合。
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from .domain import (CustomerId, CustomerRepository, DomainError, DomainEvent, Money, Order, OrderId,
                     OrderRepository, PricingService, ProductId)


class EventPublisher(Protocol):
    def publish(self, events: list[DomainEvent]) -> None: ...


@dataclass(frozen=True)
class Item:
    product_id: str
    name: str
    unit_price_cents: int
    quantity: int


class OrderApplicationService:
    def __init__(self, orders: OrderRepository, customers: CustomerRepository, pricing: PricingService,
                 publisher: EventPublisher) -> None:
        self.orders, self.customers, self.pricing, self.publisher = orders, customers, pricing, publisher

    def place_order(self, customer_id: str, items: list[Item]) -> OrderId:
        customer = self.customers.find_by_id(CustomerId(customer_id))
        if customer is None:
            raise DomainError(f"顾客不存在：{customer_id}")
        order = Order.draft(customer.id)
        for i in items:
            order.add_item(ProductId(i.product_id), i.name, Money(i.unit_price_cents), i.quantity)
        order.apply_discount(self.pricing.member_discount(order, customer))   # 跨聚合规则交给领域服务
        order.place()                                                          # 不变量由订单自己检查
        self.orders.save(order)
        self.publisher.publish(order.pull_events())                            # 保存成功后才发布
        return order.id

    def pay(self, order_id: str, amount_cents: int) -> None:
        order = self.load(order_id)
        order.pay(Money(amount_cents))
        self.orders.save(order)
        self.publisher.publish(order.pull_events())

    def cancel(self, order_id: str, reason: str) -> None:
        order = self.load(order_id)
        order.cancel(reason)
        self.orders.save(order)
        self.publisher.publish(order.pull_events())

    def load(self, order_id: str) -> Order:
        order = self.orders.find_by_id(OrderId(order_id))
        if order is None:
            raise DomainError(f"订单不存在：{order_id}")
        return order
