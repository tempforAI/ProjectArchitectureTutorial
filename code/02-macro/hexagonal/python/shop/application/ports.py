"""
出站端口（Driven Ports）：业务核心「需要外界提供什么」。
用 typing.Protocol 定义：适配器不用继承它，只要方法对得上就行（鸭子类型 + 类型检查）。
接口由业务核心定义、按业务的语言命名；实现放在 shop.adapters 里。这就是依赖倒置。
"""
from __future__ import annotations

from contextlib import AbstractContextManager
from typing import Protocol

from shop.domain import Order, Product


class ProductRepository(Protocol):
    def find_by_id(self, product_id: int) -> Product | None: ...

    def find_all(self) -> list[Product]: ...


class StockRepository(Protocol):
    """只管存取，「够不够」由业务核心判断"""

    def quantity_of(self, product_id: int) -> int: ...

    def save(self, product_id: int, quantity: int) -> None: ...


class OrderRepository(Protocol):
    def save(self, order: Order) -> Order: ...

    def find_by_id(self, order_id: int) -> Order | None: ...


class Notifier(Protocol):
    def order_placed(self, order: Order) -> None: ...


class Transactions(Protocol):
    """事务边界由业务决定，事务怎么实现由适配器决定。用法：with tx.transaction(): ..."""

    def transaction(self) -> AbstractContextManager[None]: ...
