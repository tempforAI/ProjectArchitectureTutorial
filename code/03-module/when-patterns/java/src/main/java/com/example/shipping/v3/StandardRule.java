package com.example.shipping.v3;

import com.example.shipping.ShippingOrder;

/** 普通快递：会员全免；偏远地区加 15 元且不参与包邮；否则满 99 包邮 */
class StandardRule implements ShippingRule {
    public String kind() {
        return "STANDARD";
    }

    public long fee(ShippingOrder o) {
        if (o.member()) {
            return 0;
        }
        long fee = Weights.firstAndExtra(o.weightGram(), 800, 200);
        if (Weights.remote(o.city())) {
            return fee + 1500;
        }
        return o.subtotalCents() >= 9900 ? 0 : fee;
    }
}
