"""
状态机（State Machine）：订单状态流转

痛点：订单有 待付款、已付款、已发货、已完成、已取消。代码里到处是 if status == "PAID" and ...，
      规则散落在十几个函数里，漏判一次就会出现「已取消的订单被发货了」。
做法：把「在什么状态下、发生什么事件、变成什么状态」写成一张表，所有状态变化都必须查这张表。

运行：python state_machine.py
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class Status(Enum):
    CREATED = "待付款"
    PAID = "已付款"
    SHIPPED = "已发货"
    COMPLETED = "已完成"
    CANCELLED = "已取消"


class Event(Enum):
    PAY = "付款"
    SHIP = "发货"
    CONFIRM = "确认收货"
    CANCEL = "取消"


@dataclass(frozen=True)
class Transition:
    to: Status
    side_effect: str = ""


class IllegalTransition(Exception):
    pass


# 转移表：一眼就能看清所有合法的状态变化。产品经理也能看懂，可以直接拿来对需求。
ORDER_RULES: dict[tuple[Status, Event], Transition] = {
    (Status.CREATED, Event.PAY): Transition(Status.PAID, "扣减库存"),
    (Status.CREATED, Event.CANCEL): Transition(Status.CANCELLED, "释放锁定的库存"),
    (Status.PAID, Event.SHIP): Transition(Status.SHIPPED, "生成物流单"),
    (Status.PAID, Event.CANCEL): Transition(Status.CANCELLED, "原路退款"),
    (Status.SHIPPED, Event.CONFIRM): Transition(Status.COMPLETED, "发放积分"),
}


class OrderStateMachine:
    def __init__(self, rules: dict[tuple[Status, Event], Transition]) -> None:
        self.rules = rules

    def fire(self, current: Status, event: Event) -> Transition:
        t = self.rules.get((current, event))
        if t is None:
            raise IllegalTransition(f"订单状态为「{current.value}」时不能「{event.value}」")
        return t

    def allowed(self, current: Status) -> list[Event]:
        """当前状态下允许做哪些操作（前端可以据此决定显示哪些按钮）"""
        return [e for (s, e) in self.rules if s == current]


@dataclass
class Order:
    id: str
    sm: OrderStateMachine
    status: Status = Status.CREATED
    history: list[str] = field(default_factory=list)

    def on(self, event: Event) -> None:
        """订单只通过状态机改状态，自己不写任何 if status == ..."""
        t = self.sm.fire(self.status, event)
        note = f"（{t.side_effect}）" if t.side_effect else ""
        self.history.append(f"{self.status.value} --{event.value}--> {t.to.value}{note}")
        self.status = t.to


def main() -> None:
    sm = OrderStateMachine(ORDER_RULES)
    o1 = Order("O1", sm)
    for e in (Event.PAY, Event.SHIP, Event.CONFIRM):
        o1.on(e)
    for h in o1.history:
        print(f"    {h}")
    assert o1.status is Status.COMPLETED
    print("  ✅ 正常流程：待付款 → 已付款 → 已发货 → 已完成")

    o2 = Order("O2", sm)
    o2.on(Event.PAY)
    o2.on(Event.CANCEL)
    assert "原路退款" in o2.history[1]
    print("  ✅ 已付款再取消：自动带上「原路退款」")
    for order, event in ((o2, Event.SHIP), (Order("O3", sm), Event.SHIP)):
        try:
            order.on(event)
        except IllegalTransition as ex:
            print(f"  ✅ 被拒绝：{ex}")
    assert sm.allowed(Status.SHIPPED) == [Event.CONFIRM]
    print("  ✅ 已发货时，页面上只显示「确认收货」按钮")


if __name__ == "__main__":
    main()
