"""基础设施层：仓储和事件发布的具体实现。这里用内存版，换成数据库时领域层一行不用改。"""
from __future__ import annotations

from .domain import Customer, CustomerId, DomainEvent, Order, OrderId


class InMemoryOrderRepository:
    def __init__(self) -> None:
        self._store: dict[OrderId, Order] = {}

    def save(self, order: Order) -> None:
        self._store[order.id] = order

    def find_by_id(self, order_id: OrderId) -> Order | None:
        return self._store.get(order_id)


class InMemoryCustomerRepository:
    def __init__(self, *customers: Customer) -> None:
        self._store = {c.id: c for c in customers}

    def find_by_id(self, customer_id: CustomerId) -> Customer | None:
        return self._store.get(customer_id)


class RecordingEventPublisher:
    def __init__(self, echo: bool = False) -> None:
        self.published: list[DomainEvent] = []
        self.echo = echo

    def publish(self, events: list[DomainEvent]) -> None:
        self.published.extend(events)
        if self.echo:
            for e in events:
                print(f"    📣 事件：{type(e).__name__}{_fields(e)}")


def _fields(e: DomainEvent) -> str:
    return "(" + ", ".join(f"{k}={v}" for k, v in vars(e).items()) + ")"
