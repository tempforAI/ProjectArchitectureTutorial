package com.example.shipping.v3;

import com.example.shipping.ShippingOrder;

/** 大件物流：20kg 起；每 kg 1.5 元，最低 50 元；偏远地区加 50 元 */
class BulkyRule implements ShippingRule {
    public String kind() {
        return "BULKY";
    }

    public long fee(ShippingOrder o) {
        if (o.weightGram() < 20000) {
            throw new IllegalArgumentException("大件物流要求 20kg 以上");
        }
        long fee = Math.max(5000, Weights.kg(o.weightGram()) * 150L);
        return Weights.remote(o.city()) ? fee + 5000 : fee;
    }
}
