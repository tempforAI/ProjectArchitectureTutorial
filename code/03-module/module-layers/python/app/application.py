"""应用层：一个函数一个用例，负责编排和事务边界，不写业务规则。"""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass

from .domain import DomainError, Order
from .infrastructure import SqliteOrderRepository, SqliteProductRepository, transaction


@dataclass(frozen=True)
class PlaceOrderItem:
    """应用层自己的入参，和 HTTP 无关：消息消费者、命令行脚本也能直接构造它。"""

    sku: str
    quantity: int


class OrderNotFound(Exception):
    def __init__(self, order_id: int) -> None:
        super().__init__(f"订单 {order_id} 不存在")


class OrderApplicationService:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn
        self.products = SqliteProductRepository(conn)
        self.orders = SqliteOrderRepository(conn)

    def place_order(self, items: list[PlaceOrderItem]) -> Order:
        # 事务边界 = 用例边界：下面任何一步抛异常，前面扣的库存全部回滚
        with transaction(self.conn):
            order = Order()
            for item in items:
                product = self.products.find_by_sku(item.sku)
                if product is None:
                    raise DomainError("PRODUCT_NOT_FOUND", f"商品 {item.sku} 不存在")
                order.add_line(product, item.quantity)
            order.place()
            for line in order.lines:
                if not self.products.deduct_stock(line.sku, line.quantity):
                    raise DomainError("INSUFFICIENT_STOCK", f"{line.name} 库存不足")
            self.orders.save(order)
        return order

    def get_order(self, order_id: int) -> Order:
        order = self.orders.find_by_id(order_id)
        if order is None:
            raise OrderNotFound(order_id)
        return order
