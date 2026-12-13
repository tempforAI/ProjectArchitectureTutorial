"""
业务层：下单的所有规则都在这里，而且只在这里。
它不知道 HTTP（不 import fastapi），也不知道数据存在哪（只调用 repository 的方法）。
所以同一个 place_order，既可以被 api 层调用，也可以被定时任务、消息消费者、单元测试调用。
"""
from __future__ import annotations

from dataclasses import dataclass

from app.domain import BusinessError, Order, OrderLine
from app.repositories import OrderRepository, ProductRepository, StockRepository, TransactionRunner

DISCOUNT_THRESHOLD = 300
DISCOUNT_AMOUNT = 30


@dataclass(frozen=True)
class Item:
    """业务层的入参：一个简单的「下单命令」，和 HTTP 的请求体是两个东西"""
    product_id: int
    quantity: int


def calc_discount(amount: int) -> int:
    """满 300 减 30。单独抽出来，方便单元测试，也方便以后改成策略模式（第 3 章）"""
    return DISCOUNT_AMOUNT if amount >= DISCOUNT_THRESHOLD else 0


class NotificationService:
    """通知（发短信）。真实项目里这里会调用短信服务商的 SDK"""

    def __init__(self) -> None:
        self.sent: list[str] = []

    def send_sms(self, user_id: str, text: str) -> None:
        print(f"  [service] 发短信给 {user_id}")
        self.sent.append(f"给 {user_id} 发短信：{text}")


class ProductService:
    """
    商品业务。查商品列表几乎没有业务规则，这一层只是「原样转交」：
    这就是分层架构常被吐槽的「污水池（sinkhole）」现象，正文 2.2.6 节会讲怎么看待它。
    """

    def __init__(self, products: ProductRepository, stock: StockRepository) -> None:
        self._products, self._stock = products, stock

    def list_with_stock(self) -> list[dict]:
        return [{"id": p.id, "name": p.name, "price": p.price, "stock": self._stock.find_quantity(p.id)}
                for p in self._products.find_all()]


class OrderService:
    def __init__(self, products: ProductRepository, stock: StockRepository, orders: OrderRepository,
                 tx: TransactionRunner, notifications: NotificationService) -> None:
        self._products, self._stock, self._orders = products, stock, orders
        self._tx, self._notifications = tx, notifications

    def place_order(self, user_id: str, items: list[Item]) -> Order:
        print(f"  [service] 开始下单，用户 {user_id}")
        if not items:
            raise BusinessError(BusinessError.INVALID, "购物车是空的")
        with self._tx.transaction():
            lines: list[OrderLine] = []
            for item in items:
                if item.quantity <= 0:
                    raise BusinessError(BusinessError.INVALID, "数量必须大于 0")
                p = self._products.find_by_id(item.product_id)
                if p is None:
                    raise BusinessError(BusinessError.NOT_FOUND, f"商品不存在：{item.product_id}")
                left = self._stock.find_quantity(p.id)
                if left < item.quantity:
                    raise BusinessError(BusinessError.CONFLICT, f"库存不足：{p.name} 只剩 {left} 件")
                self._stock.update_quantity(p.id, left - item.quantity)
                lines.append(OrderLine(p.id, p.name, p.price, item.quantity))
            amount = sum(line.subtotal for line in lines)
            order = self._orders.insert(user_id, lines, amount, calc_discount(amount))
            self._notifications.send_sms(user_id, f"您的订单 {order.id} 已创建，应付 {order.total} 元")
            return order

    def get_order(self, oid: int) -> Order:
        order = self._orders.find_by_id(oid)
        if order is None:
            raise BusinessError(BusinessError.NOT_FOUND, f"订单不存在：{oid}")
        return order


class AdminService:
    """演示用：把数据恢复成初始状态"""

    def __init__(self, products: ProductRepository, stock: StockRepository, orders: OrderRepository,
                 notifications: NotificationService) -> None:
        self._all = (products, stock, orders)
        self._notifications = notifications

    def reset(self) -> None:
        for repo in self._all:
            repo.reset()
        self._notifications.sent.clear()
