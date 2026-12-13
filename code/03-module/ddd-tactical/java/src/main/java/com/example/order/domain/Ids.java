package com.example.order.domain;

import java.util.UUID;

/**
 * 各种 ID 也是值对象。
 *
 * 为什么不直接用 String？因为 placeOrder(String customerId, String productId) 很容易把两个参数传反，
 * 编译器发现不了；换成 CustomerId、ProductId 两个类型，传反了直接编译不过。
 */
public final class Ids {
    private Ids() {
    }

    public record OrderId(String value) {
        public static OrderId next() {
            return new OrderId("O-" + UUID.randomUUID().toString().substring(0, 8));
        }

        @Override
        public String toString() {
            return value;
        }
    }

    public record CustomerId(String value) {
        @Override
        public String toString() {
            return value;
        }
    }

    public record ProductId(String value) {
    }
}
