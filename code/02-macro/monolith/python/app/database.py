"""
一个放在内存里的「数据库」，让例子不依赖 MySQL 也能跑。

单体最典型的特征之一：所有功能共用这一个数据库。
为了让「共用」的后果看得见，这里用一把锁模拟数据库的表锁：
谁拿着锁，别人就只能等（真实世界里，一条慢 SQL 锁住了表，其他功能也会一起变慢）。
"""
from __future__ import annotations

import threading
from contextlib import contextmanager
from dataclasses import dataclass, field


@dataclass
class Product:
    id: int
    name: str
    price: int


@dataclass
class Database:
    products: dict[int, Product] = field(default_factory=dict)
    stock: dict[int, int] = field(default_factory=dict)
    orders: dict[int, dict] = field(default_factory=dict)
    notifications: list[str] = field(default_factory=list)
    order_seq: int = 0
    # 模拟数据库锁：同一时刻只允许一个「事务」操作数据
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def __post_init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.products = {1: Product(1, "机械键盘", 299), 2: Product(2, "无线鼠标", 99), 3: Product(3, "显示器", 1299)}
        self.stock = {1: 10, 2: 5, 3: 2}
        self.orders = {}
        self.notifications = []
        self.order_seq = 0

    @contextmanager
    def transaction(self):
        """
        在一个「事务」里执行：拿到锁才能执行；中途抛异常，就把数据恢复成执行前的样子（回滚）。
        真实项目里这就是 SQLAlchemy 的 session / 数据库事务。
        """
        with self._lock:
            stock_before = dict(self.stock)
            orders_before = set(self.orders)
            notify_size = len(self.notifications)
            try:
                yield self
            except Exception:
                self.stock = stock_before                                         # 库存恢复原样
                self.orders = {k: v for k, v in self.orders.items() if k in orders_before}  # 新写的订单撤掉
                del self.notifications[notify_size:]
                raise


db = Database()
