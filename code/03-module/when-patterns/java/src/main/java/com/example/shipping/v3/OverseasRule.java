package com.example.shipping.v3;

import com.example.shipping.ShippingOrder;

/** 海外直邮：45 元 + 每 500 克 10 元 */
class OverseasRule implements ShippingRule {
    public String kind() {
        return "OVERSEAS";
    }

    public long fee(ShippingOrder o) {
        int units = (o.weightGram() + 499) / 500;
        return 4500 + units * 1000L;
    }
}
