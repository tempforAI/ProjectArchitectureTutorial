package com.example.shipping.v3;

import com.example.shipping.ShippingOrder;

/** 到店自提：不收运费 */
class PickupRule implements ShippingRule {
    public String kind() {
        return "PICKUP";
    }

    public long fee(ShippingOrder o) {
        return 0;
    }
}
