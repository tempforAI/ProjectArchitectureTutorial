"""
D：依赖倒置原则（Dependency Inversion Principle）
高层的业务代码不应该依赖低层的技术细节，两者都应该依赖「抽象」（接口），
而且这个接口由高层（业务）来定义，说业务的语言。

场景：跨境商品要按汇率把美元价换算成人民币价。
运行：python dip.py
"""
from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from typing import Protocol


# ============ 反例：业务直接依赖某家银行的 SDK ============

class BankRateSdk:
    """某银行的汇率 SDK（低层细节）。真实环境要联网、要密钥，偶尔还会超时。"""
    calls = 0

    def query_rate(self, pair: str, api_key: str) -> str:
        BankRateSdk.calls += 1
        print(f"    🌐 [联网] 请求银行汇率接口 {pair}（真实调用，可能超时）")
        return "7.1234"   # 银行返回的是字符串


def _round(x: Decimal) -> int:
    return int(x.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


class BadPriceService:
    def __init__(self) -> None:
        # 业务类里直接创建低层 SDK，还知道它的参数格式、密钥、返回类型
        self.sdk = BankRateSdk()

    def cny_price_cents(self, usd_cents: int) -> int:
        rate = Decimal(self.sdk.query_rate("USD/CNY", "SECRET-KEY"))
        return _round(usd_cents * rate)


# ============ 正例：业务定义接口，技术细节去实现它 ============

class ExchangeRateProvider(Protocol):
    """由「价格业务」定义的接口，说的是业务语言：我要某两种货币之间的汇率。"""

    def rate(self, from_ccy: str, to_ccy: str) -> Decimal: ...


class CrossBorderPriceService:
    """高层业务：只依赖接口，完全不知道汇率从哪来"""

    def __init__(self, rates: ExchangeRateProvider) -> None:
        self.rates = rates

    def cny_price_cents(self, usd_cents: int) -> int:
        return _round(usd_cents * self.rates.rate("USD", "CNY"))


class BankRateProvider:
    """低层细节一：对接银行 SDK（适配成业务需要的样子）"""

    def __init__(self) -> None:
        self.sdk = BankRateSdk()

    def rate(self, from_ccy: str, to_ccy: str) -> Decimal:
        return Decimal(self.sdk.query_rate(f"{from_ccy}/{to_ccy}", "SECRET-KEY"))


class FixedRateProvider:
    """低层细节二：固定汇率（测试用，或者银行接口挂了时的兜底）"""

    def __init__(self, value: str) -> None:
        self.value = Decimal(value)

    def rate(self, from_ccy: str, to_ccy: str) -> Decimal:
        return self.value


def check(ok: bool, what: str) -> None:
    assert ok, f"❌ {what}"
    print(f"  ✅ {what}")


if __name__ == "__main__":
    print("反例：想测一下换算逻辑，却必须真的联网调用银行")
    bad = BadPriceService().cny_price_cents(1999)
    print(f"  19.99 美元 = {bad} 分人民币，联网次数 {BankRateSdk.calls}")

    print("\n正例：测试时注入固定汇率，不联网、结果可预期")
    BankRateSdk.calls = 0
    test = CrossBorderPriceService(FixedRateProvider("7.00"))
    check(test.cny_price_cents(1999) == 13993, "19.99 美元 × 7.00 = 139.93 元")
    check(BankRateSdk.calls == 0, "测试过程没有联网")
    prod = CrossBorderPriceService(BankRateProvider())
    check(prod.cny_price_cents(1999) == 14240, "生产环境注入银行实现：19.99 × 7.1234 ≈ 142.40 元")
    print("  换一家银行？新写一个 ExchangeRateProvider 实现，CrossBorderPriceService 不用改。")
