package com.example.layers.application;

public class OrderNotFoundException extends RuntimeException {
    public OrderNotFoundException(long id) {
        super("订单 " + id + " 不存在");
    }
}
