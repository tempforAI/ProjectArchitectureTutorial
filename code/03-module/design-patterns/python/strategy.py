"""
策略模式（Strategy）：支付方式选择

痛点：支付宝、微信、花呗分期……每种支付方式的手续费和支付动作都不一样，全写在一个 if-elif 里，
      每接一个新渠道都要改它。
做法：把「一种支付方式」封装成一个策略，它们有相同的方法；收银台按用户选择挑一个来用。

Python 小贴士：策略不一定非要写成类。如果策略只有一个方法、没有状态，直接用函数也行（见文件末尾）。
运行：python strategy.py
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Protocol


@dataclass(frozen=True)
class PayResult:
    channel: str
    amount_cents: int
    fee_cents: int
    detail: str


class PaymentStrategy(Protocol):
    channel: str

    def pay(self, order_id: str, amount: int) -> PayResult: ...


class AlipayStrategy:
    channel = "ALIPAY"

    def pay(self, order_id: str, amount: int) -> PayResult:
        return PayResult(self.channel, amount, amount * 6 // 1000, f"跳转支付宝收银台，订单 {order_id}")


class WechatPayStrategy:
    channel = "WECHAT"

    def pay(self, order_id: str, amount: int) -> PayResult:
        return PayResult(self.channel, amount, amount * 6 // 1000, f"拉起微信支付，订单 {order_id}")


class InstallmentStrategy:
    """花呗分期：用户要多付分期手续费，计算方式和前两个完全不同"""
    RATES = {3: 23, 6: 45, 12: 75}   # 千分比

    def __init__(self, periods: int) -> None:
        self.periods = periods
        self.channel = f"INSTALLMENT_{periods}"

    def pay(self, order_id: str, amount: int) -> PayResult:
        fee = amount * self.RATES[self.periods] // 1000
        per_period = -(-(amount + fee) // self.periods)   # 向上取整
        return PayResult(self.channel, amount + fee, fee, f"分 {self.periods} 期，每期 {per_period} 分")


class Checkout:
    """收银台（上下文）：只负责「按渠道名挑一个策略」，不知道任何一种支付的细节"""

    def __init__(self, strategies: list[PaymentStrategy]) -> None:
        self.strategies = {s.channel: s for s in strategies}

    def pay(self, channel: str, order_id: str, amount: int) -> PayResult:
        strategy = self.strategies.get(channel)
        if strategy is None:
            raise ValueError(f"不支持的支付方式：{channel}")
        return strategy.pay(order_id, amount)


# 函数版策略：在 Python 里，一个「只有一个方法、没有状态」的策略可以就是一个函数
FeeRule = Callable[[int], int]
FEE_RULES: dict[str, FeeRule] = {
    "ALIPAY": lambda amount: amount * 6 // 1000,
    "BALANCE": lambda amount: 0,          # 余额支付不收手续费
}


def main() -> None:
    checkout = Checkout([AlipayStrategy(), WechatPayStrategy(), InstallmentStrategy(3), InstallmentStrategy(12)])
    for ch in ["ALIPAY", "WECHAT", "INSTALLMENT_3", "INSTALLMENT_12"]:
        r = checkout.pay(ch, "O1001", 99900)
        print(f"  {ch:<15} 实付 {r.amount_cents:>6} 分，手续费 {r.fee_cents:>4} 分 | {r.detail}")
    assert checkout.pay("INSTALLMENT_12", "O1", 99900).amount_cents == 107392
    print("  ✅ 12 期分期：999 元 + 7.5% 手续费 = 1073.92 元")
    try:
        checkout.pay("BITCOIN", "O1", 100)
    except ValueError as e:
        print(f"  ✅ 不认识的渠道直接报错：{e}")
    print(f"  函数版策略：余额支付手续费 = {FEE_RULES['BALANCE'](99900)} 分")


if __name__ == "__main__":
    main()
