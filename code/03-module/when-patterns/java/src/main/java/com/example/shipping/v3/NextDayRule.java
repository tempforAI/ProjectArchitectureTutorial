package com.example.shipping.v3;

import com.example.shipping.ShippingOrder;

/** 次日达：不送偏远地区；首重 18 元，续重每 kg 6 元；会员半价 */
class NextDayRule implements ShippingRule {
    public String kind() {
        return "NEXT_DAY";
    }

    public long fee(ShippingOrder o) {
        Weights.rejectRemote(o.city(), "次日达不支持偏远地区");
        long fee = Weights.firstAndExtra(o.weightGram(), 1800, 600);
        return o.member() ? fee / 2 : fee;
    }
}
