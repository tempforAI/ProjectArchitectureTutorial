package com.example.order.domain;

public enum OrderStatus {
    DRAFT("草稿"), PLACED("已下单"), PAID("已支付"), CANCELLED("已取消");

    public final String label;

    OrderStatus(String label) {
        this.label = label;
    }
}
