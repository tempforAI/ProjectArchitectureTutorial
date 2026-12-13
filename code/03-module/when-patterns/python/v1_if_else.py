"""
第一版：只有两种配送方式。

这时候 if-else 就是最好的写法：所有规则在一屏之内，没有接口、没有注册表，新人一眼就懂。
"""
from model import ShippingOrder


def fee(o: ShippingOrder) -> int:
    if o.kind == "STANDARD":
        # 普通快递：满 99 包邮，否则首重 1kg 8 元，续重每 kg 2 元
        if o.subtotal_cents >= 9900:
            return 0
        kg = max(1, -(-o.weight_gram // 1000))
        return 800 + (kg - 1) * 200
    elif o.kind == "SAME_CITY":
        # 同城配送：只送仓库所在的上海，满 199 包邮，否则一口价 12 元
        if o.city != "上海":
            raise ValueError("同城配送只支持上海")
        return 0 if o.subtotal_cents >= 19900 else 1200
    raise ValueError(f"不支持的配送方式：{o.kind}")
