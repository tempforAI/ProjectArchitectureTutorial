package com.example.layers.web.dto;

import com.example.layers.domain.Order;

import java.util.List;

/**
 * 响应 DTO：决定前端能看到什么。直接返回领域对象 Order 会把内部字段和方法名
 * 绑死成接口契约，以后改个字段名就是破坏性变更。
 */
public record OrderResponse(long id, String status, long totalCents, String total, List<Line> lines) {
    public record Line(String sku, String name, int quantity, long subtotalCents) {
    }

    public static OrderResponse from(Order order) {
        List<Line> lines = order.lines().stream()
                .map(l -> new Line(l.sku(), l.name(), l.quantity(), l.subtotalCents()))
                .toList();
        long cents = order.totalCents();
        return new OrderResponse(order.id(), order.status().name(), cents, yuan(cents), lines);
    }

    public static String yuan(long cents) {
        return String.format("%d.%02d", cents / 100, cents % 100);
    }
}
