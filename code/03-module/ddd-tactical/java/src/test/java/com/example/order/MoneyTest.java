package com.example.order;

import com.example.order.domain.DomainException;
import com.example.order.domain.Money;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class MoneyTest {

    @Test
    void 值对象按值相等() {
        assertEquals(Money.cny(100), Money.cny(100));
    }

    @Test
    void 运算返回新对象原对象不变() {
        Money a = Money.cny(100);
        Money b = a.plus(Money.cny(50));
        assertEquals(100, a.cents());
        assertEquals(150, b.cents());
    }

    @Test
    void 不能为负数也不能混币种() {
        assertThrows(DomainException.class, () -> Money.cny(-1));
        assertThrows(DomainException.class, () -> Money.cny(100).minus(Money.cny(101)));
        assertThrows(DomainException.class, () -> Money.cny(100).plus(new Money(100, "USD")));
    }

    @Test
    void 打折四舍五入到分() {
        assertEquals(29070, Money.cny(30600).percent(95).cents());
        assertEquals(1, Money.cny(1).percent(95).cents());   // 0.95 分四舍五入为 1 分
    }
}
