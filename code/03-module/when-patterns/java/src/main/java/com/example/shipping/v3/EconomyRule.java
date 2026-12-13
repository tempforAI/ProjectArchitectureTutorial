package com.example.shipping.v3;

import com.example.shipping.ShippingOrder;

/** 经济快递：不送偏远地区；会员或满 59 包邮；否则首重 6 元，续重每 kg 1.5 元 */
class EconomyRule implements ShippingRule {
    public String kind() {
        return "ECONOMY";
    }

    public long fee(ShippingOrder o) {
        Weights.rejectRemote(o.city(), "经济快递不送偏远地区");
        if (o.member() || o.subtotalCents() >= 5900) {
            return 0;
        }
        return Weights.firstAndExtra(o.weightGram(), 600, 150);
    }
}
