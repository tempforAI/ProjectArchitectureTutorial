"""
观察者模式（Observer）：下单后通知

痛点：下单后要发短信、加积分、通知仓库、更新推荐……每加一件事就改一次下单代码；
      而且某一件事失败（比如仓库系统超时），不应该让整个下单失败。
做法：下单服务只「发布」事件：订单已创建。谁关心谁「订阅」。

运行：python observer.py
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Callable


@dataclass(frozen=True)
class OrderPlaced:
    """事件：描述「已经发生的一件事」，用过去时命名"""
    order_id: str
    user_id: str
    amount_cents: int


Listener = Callable[[OrderPlaced], None]


class EventBus:
    """一个极简的事件总线（Spring 里对应 ApplicationEventPublisher + @EventListener）"""

    def __init__(self) -> None:
        self._listeners: dict[str, Listener] = {}
        self.errors: list[str] = []

    def subscribe(self, name: str, listener: Listener) -> None:
        self._listeners[name] = listener

    def publish(self, event: OrderPlaced) -> None:
        for name, listener in self._listeners.items():
            try:
                listener(event)
            except Exception as ex:   # 一个订阅者出错，不影响其他订阅者，也不影响下单本身
                self.errors.append(f"{name}：{ex}")
                print(f"    ⚠️ 订阅者「{name}」出错，已记录，稍后重试：{ex}")


class OrderService:
    """下单服务：只依赖事件总线，完全不知道下单后会发生哪些事"""

    def __init__(self, bus: EventBus) -> None:
        self.bus = bus
        self._seq = 0

    def place(self, user_id: str, amount: int) -> str:
        self._seq += 1
        order_id = f"O{self._seq}"
        print(f"  🛒 订单 {order_id} 已保存")
        self.bus.publish(OrderPlaced(order_id, user_id, amount))
        return order_id


def build() -> tuple[EventBus, OrderService, dict, list]:
    bus = EventBus()
    points: dict[str, int] = defaultdict(int)
    sms: list[str] = []

    def send_sms(e: OrderPlaced) -> None:
        sms.append(e.user_id)
        print(f"    📱 短信：订单 {e.order_id} 已创建")

    def add_points(e: OrderPlaced) -> None:
        points[e.user_id] += e.amount_cents // 100
        print(f"    🎁 积分 +{e.amount_cents // 100}")

    def notify_warehouse(e: OrderPlaced) -> None:
        if e.amount_cents > 1_000_000:
            raise TimeoutError("仓库系统超时")
        print("    📦 通知仓库备货")

    bus.subscribe("短信通知", send_sms)
    bus.subscribe("积分", add_points)
    bus.subscribe("仓库备货", notify_warehouse)
    return bus, OrderService(bus), points, sms


def main() -> None:
    bus, service, points, sms = build()
    service.place("u1", 25800)
    assert len(sms) == 1 and points["u1"] == 258
    print("  ✅ 一次下单，三个订阅者各自完成自己的事")

    print("\n  新需求：下单后更新推荐系统。只需要再订阅一个，OrderService 不用改：")
    recommend: list[str] = []
    bus.subscribe("推荐系统", lambda e: recommend.append(e.order_id))
    service.place("u2", 2_000_000)
    assert recommend == ["O2"] and len(bus.errors) == 1 and points["u2"] == 20000
    print("  ✅ 仓库系统超时，但订单照样成功，积分和推荐也照样处理了")


if __name__ == "__main__":
    main()
