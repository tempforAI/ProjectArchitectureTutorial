"""三个版本共用的输入：计算运费需要的全部信息"""
from __future__ import annotations

from dataclasses import dataclass, replace


@dataclass(frozen=True)
class ShippingOrder:
    kind: str              # 配送方式，例如 STANDARD、SAME_CITY
    weight_gram: int       # 包裹重量（克）
    city: str              # 收货城市
    subtotal_cents: int    # 商品金额（分），用来判断是否满额包邮
    member: bool = False   # 是否会员

    def as_member(self) -> "ShippingOrder":
        return replace(self, member=True)
