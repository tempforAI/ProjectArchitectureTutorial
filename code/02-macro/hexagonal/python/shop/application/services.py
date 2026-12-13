"""
用例：编排业务流程。只认识端口（接口），不知道背后是内存还是 SQLite，也不知道请求来自 HTTP 还是测试。
"""
from __future__ import annotations

from dataclasses import dataclass

from shop.domain import DomainError, Kind, Order, OrderLine

from .ports import Notifier, OrderRepository, ProductRepository, StockRepository, Transactions


@dataclass(frozen=True)
class Item:
    product_id: int
    quantity: int


@dataclass(frozen=True)
class ProductStock:
    id: int
    name: str
    price: int
    stock: int


class PlaceOrderService:
    """入站端口「下单」的实现"""

    def __init__(self, products: ProductRepository, stock: StockRepository, orders: OrderRepository,
                 notifier: Notifier, tx: Transactions):
        self._products, self._stock, self._orders = products, stock, orders
        self._notifier, self._tx = notifier, tx

    def place_order(self, user_id: str, items: list[Item]) -> Order:
        with self._tx.transaction():
            lines = []
            for item in items:
                if item.quantity <= 0:
                    raise DomainError(Kind.INVALID, "数量必须大于 0")
                p = self._products.find_by_id(item.product_id)
                if p is None:
                    raise DomainError(Kind.NOT_FOUND, f"商品不存在：{item.product_id}")
                left = self._stock.quantity_of(p.id)
                if left < item.quantity:                      # 够不够，是业务判断
                    raise DomainError(Kind.CONFLICT, f"库存不足：{p.name} 只剩 {left} 件")
                self._stock.save(p.id, left - item.quantity)
                lines.append(OrderLine(p.id, p.name, p.price, item.quantity))
            saved = self._orders.save(Order.place(user_id, lines))   # 满减规则在领域对象里
        self._notifier.order_placed(saved)                    # 事务提交以后再通知
        return saved


class QueryService:
    """入站端口「查询」的实现"""

    def __init__(self, products: ProductRepository, stock: StockRepository, orders: OrderRepository):
        self._products, self._stock, self._orders = products, stock, orders

    def list_products(self) -> list[ProductStock]:
        return [ProductStock(p.id, p.name, p.price, self._stock.quantity_of(p.id)) for p in self._products.find_all()]

    def get_order(self, order_id: int) -> Order:
        order = self._orders.find_by_id(order_id)
        if order is None:
            raise DomainError(Kind.NOT_FOUND, f"订单不存在：{order_id}")
        return order
