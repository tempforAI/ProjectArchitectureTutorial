"""
第二版：一年后，配送方式从 2 种长到了 8 种，还加了会员规则、偏远地区规则。

这是「真实项目里 if-else 长歪了」的样子，注意这些坏味道：
  1. 一个函数 80 多行，每加一种配送方式都要改它；
  2. 「按 kg 向上取整」「偏远地区判断」「会员规则」在好几个分支里重复，写法还不一样；
  3. 冷链的包邮判断用的是 >，其他都是 >=。是故意的还是手误？没人记得了；
  4. 想单独测「冷链」，必须确认前面几个分支都没拦住这个订单。

这个文件是重构前的「现状」，test_characterization.py 会把它的行为原样锁住。
"""
from model import ShippingOrder

REMOTE = {"乌鲁木齐", "拉萨", "喀什"}


def fee(o: ShippingOrder) -> int:
    k = o.kind
    remote = o.city in REMOTE
    if k == "STANDARD":
        if o.member:
            return 0                                     # 会员普通快递全免
        kg = max(1, -(-o.weight_gram // 1000))
        f = 800 + (kg - 1) * 200
        if remote:
            return f + 1500                              # 偏远地区加 15 元，且不参与满额包邮
        if o.subtotal_cents >= 9900:
            return 0
        return f
    elif k == "SAME_CITY":
        if o.city != "上海":
            raise ValueError("同城配送只支持上海")
        return 0 if o.subtotal_cents >= 19900 else 1200
    elif k == "ECONOMY":
        if o.city in REMOTE:                             # 又写了一遍偏远判断
            raise ValueError("经济快递不送偏远地区")
        if o.member or o.subtotal_cents >= 5900:
            return 0
        kg = o.weight_gram // 1000 + (0 if o.weight_gram % 1000 == 0 else 1)   # 取整写法和上面不一样
        if kg < 1:
            kg = 1
        return 600 + (kg - 1) * 150
    elif k == "NEXT_DAY":
        if remote:
            raise ValueError("次日达不支持偏远地区")
        kg = max(1, -(-o.weight_gram // 1000))
        f = 1800 + (kg - 1) * 600
        if o.member:
            f = f // 2                                   # 会员次日达半价
        return f
    elif k == "COLD_CHAIN":
        if remote:
            raise ValueError("冷链不支持偏远地区")
        if o.subtotal_cents > 29900:                     # 注意：这里是 >，不是 >=
            return 0
        kg = max(1, -(-o.weight_gram // 1000))
        return 2500 + kg * 500
    elif k == "BULKY":
        if o.weight_gram < 20000:
            raise ValueError("大件物流要求 20kg 以上")
        kg = -(-o.weight_gram // 1000)
        f = max(5000, kg * 150)
        if remote:
            f += 5000
        return f
    elif k == "OVERSEAS":
        units = -(-o.weight_gram // 500)                 # 海外按 500 克计费
        return 4500 + units * 1000
    elif k == "PICKUP":
        return 0
    else:
        raise ValueError(f"不支持的配送方式：{k}")
