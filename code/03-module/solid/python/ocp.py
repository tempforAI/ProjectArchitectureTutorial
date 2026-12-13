"""
O：开闭原则（Open/Closed Principle）
对扩展开放，对修改关闭：加新功能时，尽量「加新代码」，而不是「改旧代码」。

场景：下单送积分。运营每个月都会加新的积分活动。
运行：python ocp.py
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class Order:
    amount_cents: int
    first_order: bool
    birthday: bool
    day: str


# ============ 反例：每加一个活动，都要改这个函数 ============

def bad_points(o: Order) -> int:
    p = o.amount_cents // 100          # 每消费 1 元得 1 分
    if o.first_order:
        p += 100                       # 新人首单 +100
    if o.birthday:
        p *= 2                         # 生日双倍
    # 下个月：周五会员日 +50？在这里再加一个 if……这个函数每个月都被改一次
    return p


# ============ 正例：每个活动是一条规则，计算器对修改关闭 ============

class PointsRule(Protocol):
    def apply(self, order: Order, current: int) -> int: ...


class BaseRule:
    def apply(self, o: Order, current: int) -> int:
        return current + o.amount_cents // 100


class FirstOrderRule:
    def apply(self, o: Order, current: int) -> int:
        return current + 100 if o.first_order else current


class BirthdayRule:
    def apply(self, o: Order, current: int) -> int:
        return current * 2 if o.birthday else current


class FridayRule:
    """新活动「周五会员日 +50」：只新增这个类，PointsCalculator 一个字不改。"""

    def apply(self, o: Order, current: int) -> int:
        return current + 50 if o.day == "FRI" else current


class PointsCalculator:
    """只负责「按顺序跑一遍规则」。规则列表从外面传进来。"""

    def __init__(self, rules: list[PointsRule]) -> None:
        self.rules = list(rules)

    def points(self, o: Order) -> int:
        p = 0
        for rule in self.rules:
            p = rule.apply(o, p)
        return p


def check(ok: bool, what: str) -> None:
    assert ok, f"❌ {what}"
    print(f"  ✅ {what}")


if __name__ == "__main__":
    o = Order(25800, True, True, "FRI")
    print("反例：所有活动写在一个函数里，加活动就要改它")
    print(f"  积分 = {bad_points(o)}（周五活动还没法加，除非改代码）")

    print("\n正例：活动 = 规则，加活动 = 加一个类")
    rules: list[PointsRule] = [BaseRule(), FirstOrderRule(), BirthdayRule()]
    check(PointsCalculator(rules).points(o) == 716, "258 元 + 首单 100，生日翻倍 = 716 分")
    rules.append(FridayRule())
    check(PointsCalculator(rules).points(o) == 766, "新增 FridayRule 后 = 766 分，PointsCalculator 没改一行")
    check(PointsCalculator(rules).points(Order(1000, False, False, "MON")) == 10, "普通订单只按金额算")
