package com.example.shop.domain;

public record OrderLine(long productId, String name, int price, int quantity) {
    public int subtotal() {
        return price * quantity;
    }
}
