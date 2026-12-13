"""
L：里氏替换原则（Liskov Substitution Principle）
子类必须能「无缝替换」父类：凡是用父类的地方，换成子类后程序照样正确。

场景：售后退款。微信、支付宝都能原路退回，可「货到付款」没法线上退。
运行：python lsp.py
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Protocol, runtime_checkable


# ============ 反例：子类继承了一个它做不到的承诺 ============

class Payment(ABC):
    def __init__(self, order_id: str, amount: int) -> None:
        self.order_id, self.amount = order_id, amount

    @abstractmethod
    def pay(self) -> str: ...

    @abstractmethod
    def refund(self) -> str:
        """父类的承诺：调用 refund 就能把钱原路退回"""


class WechatPayment(Payment):
    def pay(self) -> str:
        return f"微信已扣款 {self.amount}"

    def refund(self) -> str:
        return f"微信原路退回 {self.amount}"


class CashOnDeliveryPayment(Payment):
    """货到付款：钱在快递员手里，没法线上原路退，只好抛异常，违背了父类的承诺。"""

    def pay(self) -> str:
        return f"等待快递员收款 {self.amount}"

    def refund(self) -> str:
        raise NotImplementedError("货到付款不支持线上退款")


def refund_all(payments: list[Payment]) -> list[str]:
    """售后服务以为所有 Payment 都能退，结果批量退款到一半就崩了。"""
    return [p.refund() for p in payments]


# ============ 正例：只承诺自己做得到的事 ============

class Pay(Protocol):
    order_id: str
    amount: int

    def pay(self) -> str: ...


@runtime_checkable
class Refundable(Protocol):
    """「能原路退款」是一种额外的能力，单独成为一个接口。"""
    order_id: str
    amount: int

    def pay(self) -> str: ...

    def refund(self) -> str: ...


@dataclass
class Wechat:
    order_id: str
    amount: int

    def pay(self) -> str:
        return f"微信已扣款 {self.amount}"

    def refund(self) -> str:
        return f"微信原路退回 {self.amount}"


@dataclass
class Alipay:
    order_id: str
    amount: int

    def pay(self) -> str:
        return f"支付宝已扣款 {self.amount}"

    def refund(self) -> str:
        return f"支付宝原路退回 {self.amount}"


@dataclass
class CashOnDelivery:
    order_id: str
    amount: int

    def pay(self) -> str:
        return f"等待快递员收款 {self.amount}"


def refund_online(payments: list[Refundable]) -> list[str]:
    """只接收 Refundable。Python 运行时不检查类型，但 mypy / pyright 会在你传入 CashOnDelivery 时报错。"""
    return [p.refund() for p in payments]


def after_sale(payments: list[Pay]) -> list[str]:
    """售后入口：能原路退的走线上，其余转人工（线下退款流程）"""
    result = []
    for p in payments:
        if isinstance(p, Refundable):
            result.append(p.refund())
        else:
            result.append(f"订单 {p.order_id} 转人工：联系用户线下退款 {p.amount}")
    return result


def check(ok: bool, what: str) -> None:
    assert ok, f"❌ {what}"
    print(f"  ✅ {what}")


if __name__ == "__main__":
    print("反例：CashOnDeliveryPayment 是 Payment 的子类，却做不到 refund")
    try:
        refund_all([WechatPayment("O1", 100), CashOnDeliveryPayment("O2", 200)])
    except NotImplementedError as e:
        print(f"  💥 批量退款崩溃：{e}（O1 已退，O2 卡住，数据不一致）")

    print("\n正例：「能退款」单独成为一个接口，只有做得到的才实现它")
    check(len(refund_online([Wechat("O1", 100), Alipay("O3", 300)])) == 2, "refund_online 只接收能退款的支付方式")
    r = after_sale([Wechat("O1", 100), CashOnDelivery("O2", 200)])
    for line in r:
        print(f"    {line}")
    check("转人工" in r[1], "售后流程不再崩溃，货到付款转线下处理")
