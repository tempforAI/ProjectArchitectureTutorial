package com.example.shop.domain;

import org.junit.jupiter.api.Test;

import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

/** 领域对象的测试：纯 Java，不需要 Spring、不需要数据库，几毫秒跑完 */
class OrderTest {
    @Test
    void 满300减30() {
        Order order = Order.place("u1", List.of(new OrderLine(1, "机械键盘", 299, 2)));
        assertEquals(598, order.amount());
        assertEquals(30, order.discount());
        assertEquals(568, order.total());
    }

    @Test
    void 不满300不减() {
        Order order = Order.place("u1", List.of(new OrderLine(2, "无线鼠标", 99, 3)));
        assertEquals(0, order.discount());
        assertEquals(297, order.total());
    }

    @Test
    void 购物车不能为空() {
        DomainException e = assertThrows(DomainException.class, () -> Order.place("u1", List.of()));
        assertEquals(DomainException.Kind.INVALID, e.kind());
    }
}
