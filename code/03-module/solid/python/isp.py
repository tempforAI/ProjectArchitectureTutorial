"""
I：接口隔离原则（Interface Segregation Principle）
不要强迫一个类去实现它用不上的方法。接口要小而专，而不是大而全。

场景：接入多家物流公司。顺丰什么都能做，同城跑腿只能送、不能报关、也没有冷链。
运行：python isp.py
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Protocol, runtime_checkable


# ============ 反例：一个「胖接口」 ============

class FatLogistics(ABC):
    @abstractmethod
    def create_waybill(self, order_id: str) -> str: ...

    @abstractmethod
    def track(self, waybill: str) -> str: ...

    @abstractmethod
    def declare_customs(self, order_id: str) -> str: ...

    @abstractmethod
    def cold_chain_temperature(self, waybill: str) -> float: ...


class BadCityCourier(FatLogistics):
    """同城跑腿用不上报关和冷链，却被逼着实现，只能抛异常或者返回假数据。"""

    def create_waybill(self, order_id: str) -> str:
        return f"CITY-{order_id}"

    def track(self, waybill: str) -> str:
        return "骑手距您 1.2 公里"

    def declare_customs(self, order_id: str) -> str:
        raise NotImplementedError("同城跑腿不能报关")

    def cold_chain_temperature(self, waybill: str) -> float:
        return 0.0   # 假值，调用方会误以为「温度 0 度，正常」


# ============ 正例：按能力拆成几个小接口 ============

class Shipping(Protocol):
    def create_waybill(self, order_id: str) -> str: ...

    def track(self, waybill: str) -> str: ...


@runtime_checkable
class ColdChainCapable(Protocol):
    def cold_chain_temperature(self, waybill: str) -> float: ...


@runtime_checkable
class CustomsCapable(Protocol):
    def declare_customs(self, order_id: str) -> str: ...


class CityCourier:
    """同城跑腿：只实现它做得到的"""

    def create_waybill(self, order_id: str) -> str:
        return f"CITY-{order_id}"

    def track(self, waybill: str) -> str:
        return "骑手距您 1.2 公里"


class SfExpress:
    """顺丰（示意）：能力全，就多实现几个接口"""

    def create_waybill(self, order_id: str) -> str:
        return f"SF-{order_id}"

    def track(self, waybill: str) -> str:
        return "已到达【上海转运中心】"

    def declare_customs(self, order_id: str) -> str:
        return f"报关单已提交：{order_id}"

    def cold_chain_temperature(self, waybill: str) -> float:
        return 3.5


class FreshCarrier(Shipping, ColdChainCapable, Protocol):
    """组合两个小接口：既能发货，又有冷链"""


def ship_fresh_food(carrier: FreshCarrier, order_id: str) -> str:
    """生鲜发货只依赖它需要的能力"""
    if not isinstance(carrier, ColdChainCapable):
        raise TypeError("生鲜必须用有冷链的承运商")
    wb = carrier.create_waybill(order_id)
    return f"{wb} 当前温度 {carrier.cold_chain_temperature(wb)}℃"


def check(ok: bool, what: str) -> None:
    assert ok, f"❌ {what}"
    print(f"  ✅ {what}")


if __name__ == "__main__":
    print("反例：同城跑腿被迫实现报关和冷链")
    bad = BadCityCourier()
    print(f"  冷链温度 = {bad.cold_chain_temperature('CITY-1')}℃（假数据！冰淇淋可能已经化了）")
    try:
        bad.declare_customs("O1")
    except NotImplementedError as e:
        print(f"  💥 {e}")

    print("\n正例：小接口，按需实现")
    check(all(c.create_waybill("O1") for c in [CityCourier(), SfExpress()]), "所有物流都能下运单、查轨迹")
    check("3.5" in ship_fresh_food(SfExpress(), "O9"), "生鲜发货只接受「有冷链」的承运商")
    check(not isinstance(CityCourier(), ColdChainCapable), "同城跑腿没有冷链能力，传给 ship_fresh_food 会被拒绝")
