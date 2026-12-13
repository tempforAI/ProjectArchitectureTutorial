"""
工厂模式（Factory）：创建不同渠道的支付客户端

痛点：支付宝客户端要 app_id + 私钥 + 网关地址；微信要 商户号 + API 密钥 + 证书；沙箱和生产地址还不一样。
      每个用到客户端的地方都自己创建，细节就散落在几十个地方。
做法：把「怎么创建」集中到一个工厂里，调用方只说「我要哪个渠道的客户端」。

和策略模式的区别：工厂管「怎么造出来」，策略管「造出来以后怎么干活」。
运行：python factory.py
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Protocol


class PaymentClient(Protocol):
    def create_payment(self, order_id: str, amount: int) -> str: ...


@dataclass(frozen=True)
class PayConfig:
    env: str
    props: dict

    def get(self, key: str) -> str:
        if key not in self.props:
            raise KeyError(f"缺少配置项：{key}")
        return self.props[key]


class AlipayClient:
    def __init__(self, gateway: str, app_id: str, private_key: str) -> None:
        self.gateway, self.app_id = gateway, app_id

    def create_payment(self, order_id: str, amount: int) -> str:
        return f"[支付宝 {self.gateway} app={self.app_id}] 订单 {order_id} 金额 {amount}"


class WechatPayClient:
    def __init__(self, mch_id: str, api_key: str, cert_path: str, timeout_ms: int) -> None:
        self.mch_id = mch_id

    def create_payment(self, order_id: str, amount: int) -> str:
        return f"[微信支付 商户号={self.mch_id}] 订单 {order_id} 金额 {amount}"


class PaymentClientFactory:
    """一个渠道名对应一个「创建函数」。用注册表（字典）而不是 if-elif，新渠道只需 register 一行。"""

    def __init__(self) -> None:
        self._creators: dict[str, Callable[[PayConfig], PaymentClient]] = {}
        self.register("ALIPAY", lambda cfg: AlipayClient(
            "https://openapi.alipay.com" if cfg.env == "prod" else "https://openapi-sandbox.dl.alipaydev.com",
            cfg.get("alipay.app_id"), cfg.get("alipay.private_key")))
        self.register("WECHAT", lambda cfg: WechatPayClient(
            cfg.get("wechat.mch_id"), cfg.get("wechat.api_key"), cfg.get("wechat.cert_path"),
            3000 if cfg.env == "prod" else 10000))

    def register(self, channel: str, creator: Callable[[PayConfig], PaymentClient]) -> None:
        self._creators[channel] = creator

    def create(self, channel: str, cfg: PayConfig) -> PaymentClient:
        if channel not in self._creators:
            raise ValueError(f"没有这个渠道的客户端：{channel}")
        return self._creators[channel](cfg)


PROPS = {"alipay.app_id": "2021000001", "alipay.private_key": "***", "wechat.mch_id": "1900000109",
         "wechat.api_key": "***", "wechat.cert_path": "/certs/apiclient.p12"}


class UnionPayClient:
    def create_payment(self, order_id: str, amount: int) -> str:
        return f"[银联云闪付] 订单 {order_id}"


def main() -> None:
    factory = PaymentClientFactory()
    sandbox = factory.create("ALIPAY", PayConfig("dev", PROPS))
    prod = factory.create("ALIPAY", PayConfig("prod", PROPS))
    print("  " + sandbox.create_payment("O1", 9900))
    print("  " + prod.create_payment("O1", 9900))
    assert "sandbox" in sandbox.create_payment("O1", 1)
    print("  ✅ 同一个渠道，开发环境自动用沙箱网关")
    factory.register("UNIONPAY", lambda cfg: UnionPayClient())
    assert "银联" in factory.create("UNIONPAY", PayConfig("prod", PROPS)).create_payment("O2", 1)
    print("  ✅ 新增银联：register 一行，工厂代码不改")
    try:
        factory.create("WECHAT", PayConfig("prod", {}))
    except KeyError as e:
        print(f"  ✅ 配置缺失在创建时就报错：{e}")


if __name__ == "__main__":
    main()
