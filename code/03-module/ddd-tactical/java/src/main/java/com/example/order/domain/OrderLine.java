package com.example.order.domain;

import com.example.order.domain.Ids.ProductId;

/**
 * 订单行：聚合内部的实体。
 *
 * 它有身份（在一个订单里，用 productId 区分不同的行），数量可以变；
 * 但它不是聚合根，外面拿不到它的引用去改它。所有修改都必须经过 Order，
 * 所以构造方法和 changeQuantity 都是包级可见的（只有同一个包里的 Order 能调用）。
 */
public final class OrderLine {

    static final int MAX_QUANTITY = 99;

    private final ProductId productId;
    private final String productName;
    private final Money unitPrice;      // 下单时的价格快照：商品以后调价，不影响已下的订单
    private int quantity;

    OrderLine(ProductId productId, String productName, Money unitPrice, int quantity) {
        this.productId = productId;
        this.productName = productName;
        this.unitPrice = unitPrice;
        changeQuantity(quantity);
    }

    void changeQuantity(int quantity) {
        if (quantity < 1 || quantity > MAX_QUANTITY) {
            throw new DomainException("单个商品数量必须在 1 到 " + MAX_QUANTITY + " 之间：" + quantity);
        }
        this.quantity = quantity;
    }

    public Money subtotal() {
        return unitPrice.times(quantity);
    }

    public ProductId productId() {
        return productId;
    }

    public String productName() {
        return productName;
    }

    public Money unitPrice() {
        return unitPrice;
    }

    public int quantity() {
        return quantity;
    }
}
