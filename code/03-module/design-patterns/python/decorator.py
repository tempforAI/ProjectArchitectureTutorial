"""
装饰器模式（Decorator）：优惠计算叠加
以及它和 Python「@装饰器语法」的区别

痛点：一笔订单可能同时享受「满 300 减 40」「会员 95 折」「10 元券」，组合方式很多、顺序还影响结果。
      为每种组合写一个类，类的数量会爆炸。
做法：每种优惠是一层「包装」，包住里面的计算器，在它的结果上再加工一次。

运行：python decorator.py
"""
from __future__ import annotations

import functools
import time
from typing import Protocol


# ======================= 第一部分：设计模式里的装饰器 =======================

class PriceCalculator(Protocol):
    def price(self) -> int: ...

    def describe(self) -> str: ...


class BasePrice:
    def __init__(self, cents: int) -> None:
        self.cents = cents

    def price(self) -> int:
        return self.cents

    def describe(self) -> str:
        return f"原价 {self.cents}"


class FullReduction:
    """每个装饰器都持有一个被包装的 inner，并且自己也是 PriceCalculator，所以可以一层层套"""

    def __init__(self, inner: PriceCalculator, threshold: int, minus: int) -> None:
        self.inner, self.threshold, self.minus = inner, threshold, minus

    def price(self) -> int:
        p = self.inner.price()
        return p - self.minus if p >= self.threshold else p

    def describe(self) -> str:
        return f"{self.inner.describe()} → 满{self.threshold // 100}减{self.minus // 100}"


class MemberDiscount:
    def __init__(self, inner: PriceCalculator, percent: int) -> None:
        self.inner, self.percent = inner, percent

    def price(self) -> int:
        return self.inner.price() * self.percent // 100

    def describe(self) -> str:
        return f"{self.inner.describe()} → 会员{self.percent}折"


class Coupon:
    def __init__(self, inner: PriceCalculator, value: int) -> None:
        self.inner, self.value = inner, value

    def price(self) -> int:
        return max(0, self.inner.price() - self.value)   # 券不能把价格减成负数

    def describe(self) -> str:
        return f"{self.inner.describe()} → 券{self.value // 100}元"


# ======================= 第二部分：Python 的 @装饰器 语法 =======================
# Python 的 @xxx 是一种「语法糖」：@timed 放在函数上，等于 fn = timed(fn)。
# 它和设计模式里的装饰器思想相同（包一层、加点功能、接口不变），但用途通常不同：
#   - @装饰器语法：多用于「横切关注点」，比如计时、日志、缓存、权限、重试，和业务规则无关；
#                   而且通常在定义函数时就固定了，运行时不会动态地换来换去。
#   - 装饰器模式：多用于「业务规则的组合」，比如优惠叠加，运行时根据订单动态决定包几层、按什么顺序包。

def timed(fn):
    """横切关注点：给任何函数加上耗时统计"""
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        start = time.perf_counter()
        try:
            return fn(*args, **kwargs)
        finally:
            wrapper.last_ms = (time.perf_counter() - start) * 1000
    wrapper.last_ms = 0.0
    return wrapper


@timed
def checkout_price(calc: PriceCalculator) -> int:
    return calc.price()


@functools.lru_cache(maxsize=1024)   # 标准库自带的 @装饰器：给函数加缓存
def shipping_fee(city: str) -> int:
    return 0 if city in ("上海", "杭州") else 800


def show(p: PriceCalculator) -> int:
    print(f"  {p.describe():<40} = {p.price()} 分")
    return p.price()


def main() -> None:
    base = BasePrice(32000)
    a = show(Coupon(MemberDiscount(FullReduction(base, 30000, 4000), 95), 1000))
    b = show(FullReduction(MemberDiscount(Coupon(base, 1000), 95), 30000, 4000))
    c = show(MemberDiscount(base, 95))
    assert (a, b, c) == (25600, 29450, 30400)
    print("  ✅ 先满减、再会员折、最后用券：320 → 280 → 266 → 256 元")
    print("  ✅ 换个顺序：320 → 310 → 294.5，不满 300，满减失效（顺序必须由业务规则定死）")

    print("\n  Python 的 @装饰器 语法（横切关注点）：")
    checkout_price(MemberDiscount(base, 95))
    print(f"  ✅ @timed 给结算函数加上了计时：{checkout_price.last_ms:.3f} 毫秒，函数本身一行没改")
    shipping_fee("上海"), shipping_fee("上海")
    print(f"  ✅ @lru_cache 给运费函数加上了缓存：{shipping_fee.cache_info()}")


if __name__ == "__main__":
    main()
