package com.example.layered.domain;

public record OrderLine(long productId, String name, int price, int quantity) {
    public int subtotal() {
        return price * quantity;
    }
}
