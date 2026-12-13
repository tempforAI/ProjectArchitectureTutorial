package com.example.layers.domain;

/** 订单行。单价在下单那一刻锁定，后面商品改价不影响这张订单。 */
public record OrderLine(String sku, String name, long unitPriceCents, int quantity) {
    public long subtotalCents() {
        return unitPriceCents * quantity;
    }
}
