"""
适配器模式（Adapter）：接入第三方物流

痛点：我们希望用统一的方式下运单；可顺丰 SDK 要字典、重量用千克、返回嵌套结构；
      京东物流 SDK 要它自己的对象、重量用克、失败时返回错误码而不是抛异常。
做法：定义我们自己的接口，给每家 SDK 写一个「转接头」，把对方的接口翻译成我们的接口。

运行：python adapter.py
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


# ============ 我们自己的接口（业务只认这个） ============

@dataclass(frozen=True)
class Parcel:
    order_id: str
    to_city: str
    weight_gram: int


class ShippingError(Exception):
    pass


class ShippingProvider(Protocol):
    name: str

    def create_shipment(self, p: Parcel) -> str:
        """下运单，返回运单号；失败抛 ShippingError"""
        ...


# ============ 第三方 SDK（我们改不了的代码） ============

class SfOpenApiSdk:
    """模拟顺丰开放平台 SDK：参数是字典，重量单位千克，返回嵌套字典"""

    def place_order(self, req: dict) -> dict:
        kg = req["cargo_weight_kg"]
        return {"success": True, "data": {"waybillNo": f"SF{int(kg * 1000)}{req['orderid']}"}}


@dataclass
class JdWaybill:
    bizOrderNo: str
    receiverCity: str
    grossWeight: int   # 克


@dataclass
class JdResponse:
    code: int
    deliveryId: str | None
    msg: str


class JdLogisticsSdk:
    """模拟京东物流 SDK：参数是自己的对象，重量单位克，失败返回错误码"""

    def submit(self, w: JdWaybill) -> JdResponse:
        if w.receiverCity == "拉萨":
            return JdResponse(4001, None, "超出配送范围")
        return JdResponse(0, f"JD{w.bizOrderNo}", "ok")


# ============ 适配器 ============

class SfAdapter:
    name = "顺丰"

    def __init__(self, sdk: SfOpenApiSdk | None = None) -> None:
        self.sdk = sdk or SfOpenApiSdk()

    def create_shipment(self, p: Parcel) -> str:
        resp = self.sdk.place_order({"orderid": p.order_id, "d_city": p.to_city,
                                     "cargo_weight_kg": p.weight_gram / 1000})   # 克 → 千克
        if not resp.get("success"):
            raise ShippingError("顺丰下单失败")
        return resp["data"]["waybillNo"]


class JdAdapter:
    name = "京东物流"

    def __init__(self, sdk: JdLogisticsSdk | None = None) -> None:
        self.sdk = sdk or JdLogisticsSdk()

    def create_shipment(self, p: Parcel) -> str:
        r = self.sdk.submit(JdWaybill(p.order_id, p.to_city, p.weight_gram))
        if r.code != 0:                                    # 错误码 → 统一的异常
            raise ShippingError(f"京东物流下单失败：{r.msg}")
        return r.deliveryId or ""


# ============ 业务代码：只认 ShippingProvider ============

def ship(provider: ShippingProvider, p: Parcel) -> str:
    try:
        return f"{provider.name} 运单号 {provider.create_shipment(p)}"
    except ShippingError as e:
        return f"{provider.name} 失败：{e}，换下一家"


def main() -> None:
    p = Parcel("O88", "杭州", 1500)
    for sp in (SfAdapter(), JdAdapter()):
        print("  " + ship(sp, p))
    assert SfAdapter().create_shipment(p) == "SF1500O88"
    print("  ✅ 顺丰适配器把 1500 克换算成 1.5 千克，再把嵌套结果取出来")
    msg = ship(JdAdapter(), Parcel("O89", "拉萨", 500))
    print("  " + msg)
    assert "超出配送范围" in msg
    print("  ✅ 京东的错误码被翻译成统一的异常")


if __name__ == "__main__":
    main()
