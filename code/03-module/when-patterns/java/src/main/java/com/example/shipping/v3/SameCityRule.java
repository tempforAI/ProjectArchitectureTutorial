package com.example.shipping.v3;

import com.example.shipping.ShippingOrder;

/** 同城配送：只送上海，满 199 包邮，否则 12 元 */
class SameCityRule implements ShippingRule {
    public String kind() {
        return "SAME_CITY";
    }

    public long fee(ShippingOrder o) {
        if (!o.city().equals("上海")) {
            throw new IllegalArgumentException("同城配送只支持上海");
        }
        return o.subtotalCents() >= 19900 ? 0 : 1200;
    }
}
