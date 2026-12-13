package com.example.shop.domain;

import java.util.List;

/**
 * 订单：业务规则住在这里，而不是散落在 Service 里。
 * 「订单至少一件商品」「满 300 减 30」这些规则，不管从 HTTP、定时任务还是测试里下单，都一样。
 */
public record Order(Long id, String userId, List<OrderLine> lines, int amount, int discount, int total, String status) {

    public static final int THRESHOLD = 300;
    public static final int DISCOUNT = 30;

    /** 工厂方法：创建一个新订单（还没有 id，保存以后由仓储分配） */
    public static Order place(String userId, List<OrderLine> lines) {
        if (lines == null || lines.isEmpty()) {
            throw new DomainException(DomainException.Kind.INVALID, "购物车是空的");
        }
        int amount = lines.stream().mapToInt(OrderLine::subtotal).sum();
        int discount = amount >= THRESHOLD ? DISCOUNT : 0;
        return new Order(null, userId, List.copyOf(lines), amount, discount, amount - discount, "CREATED");
    }

    public Order withId(long newId) {
        return new Order(newId, userId, lines, amount, discount, total, status);
    }
}
