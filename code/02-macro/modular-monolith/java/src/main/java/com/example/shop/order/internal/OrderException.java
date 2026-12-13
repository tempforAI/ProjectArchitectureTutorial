package com.example.shop.order.internal;

class OrderException extends RuntimeException {
    final int status;

    OrderException(int status, String message) {
        super(message);
        this.status = status;
    }
}
