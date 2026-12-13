"""订单模块的公开接口：只有一个事件。别的模块想知道「有人下单了」，就订阅它。"""
from dataclasses import dataclass


@dataclass(frozen=True)
class OrderPlaced:
    order_id: int
    user_id: str
    total: int
