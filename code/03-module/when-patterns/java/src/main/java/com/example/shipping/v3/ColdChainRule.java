package com.example.shipping.v3;

import com.example.shipping.ShippingOrder;

/** 冷链：不送偏远地区；超过 299 包邮；否则 25 元 + 每 kg 5 元 */
class ColdChainRule implements ShippingRule {
    public String kind() {
        return "COLD_CHAIN";
    }

    public long fee(ShippingOrder o) {
        Weights.rejectRemote(o.city(), "冷链不支持偏远地区");
        // 重构时原样保留 v2 的「>」。它是不是 bug，要找产品确认后，单独提一次修改，不要混在重构里。
        if (o.subtotalCents() > 29900) {
            return 0;
        }
        return 2500 + Weights.kg(o.weightGram()) * 500L;
    }
}
