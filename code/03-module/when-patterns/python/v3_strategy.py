"""
第三版：重构成策略。一种配送方式 = 一个规则函数，登记在一张表里。

Python 里不需要为每个策略写一个类：规则没有状态、只有一个方法时，函数就是最轻的策略。
@rule("XXX") 这个装饰器只做一件事：把函数登记到 RULES 表里（Flask 的 @app.route 也是这个套路）。
"""
from __future__ import annotations

from typing import Callable

from model import ShippingOrder

Rule = Callable[[ShippingOrder], int]
RULES: dict[str, Rule] = {}

# ---------- 第一步重构的成果：把 v2 里重复的小逻辑收拢成函数 ----------
REMOTE = {"乌鲁木齐", "拉萨", "喀什"}


def kg(gram: int) -> int:
    """按 kg 向上取整，最少 1kg（v2 里有两种写法，这里统一成一种）"""
    return max(1, -(-gram // 1000))


def first_and_extra(gram: int, first: int, extra_per_kg: int) -> int:
    return first + (kg(gram) - 1) * extra_per_kg


def reject_remote(city: str, message: str) -> None:
    if city in REMOTE:
        raise ValueError(message)


# ---------- 第二步：每个分支变成一个独立的规则 ----------
def rule(kind: str) -> Callable[[Rule], Rule]:
    def register(fn: Rule) -> Rule:
        if kind in RULES:
            raise ValueError(f"配送方式重复注册：{kind}")   # 防止两条规则抢同一个名字
        RULES[kind] = fn
        return fn
    return register


@rule("STANDARD")
def standard(o: ShippingOrder) -> int:
    if o.member:
        return 0
    f = first_and_extra(o.weight_gram, 800, 200)
    if o.city in REMOTE:
        return f + 1500
    return 0 if o.subtotal_cents >= 9900 else f


@rule("SAME_CITY")
def same_city(o: ShippingOrder) -> int:
    if o.city != "上海":
        raise ValueError("同城配送只支持上海")
    return 0 if o.subtotal_cents >= 19900 else 1200


@rule("ECONOMY")
def economy(o: ShippingOrder) -> int:
    reject_remote(o.city, "经济快递不送偏远地区")
    if o.member or o.subtotal_cents >= 5900:
        return 0
    return first_and_extra(o.weight_gram, 600, 150)


@rule("NEXT_DAY")
def next_day(o: ShippingOrder) -> int:
    reject_remote(o.city, "次日达不支持偏远地区")
    f = first_and_extra(o.weight_gram, 1800, 600)
    return f // 2 if o.member else f


@rule("COLD_CHAIN")
def cold_chain(o: ShippingOrder) -> int:
    reject_remote(o.city, "冷链不支持偏远地区")
    # 原样保留 v2 的「>」。它是不是 bug，要找产品确认后单独修改，不要混在重构里。
    if o.subtotal_cents > 29900:
        return 0
    return 2500 + kg(o.weight_gram) * 500


@rule("BULKY")
def bulky(o: ShippingOrder) -> int:
    if o.weight_gram < 20000:
        raise ValueError("大件物流要求 20kg 以上")
    f = max(5000, kg(o.weight_gram) * 150)
    return f + 5000 if o.city in REMOTE else f


@rule("OVERSEAS")
def overseas(o: ShippingOrder) -> int:
    return 4500 + -(-o.weight_gram // 500) * 1000


@rule("PICKUP")
def pickup(o: ShippingOrder) -> int:
    return 0


# ---------- 第三步：计算器只负责查表 ----------
def fee(o: ShippingOrder) -> int:
    r = RULES.get(o.kind)
    if r is None:
        raise ValueError(f"不支持的配送方式：{o.kind}")
    return r(o)
