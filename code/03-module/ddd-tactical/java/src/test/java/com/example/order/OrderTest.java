package com.example.order;

import com.example.order.domain.DomainEvent;
import com.example.order.domain.DomainException;
import com.example.order.domain.Ids.CustomerId;
import com.example.order.domain.Ids.ProductId;
import com.example.order.domain.Money;
import com.example.order.domain.Order;
import com.example.order.domain.OrderStatus;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertInstanceOf;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** 聚合的测试不需要数据库、不需要 Spring：new 一个订单，调方法，看结果。这是充血模型最大的好处之一。 */
class OrderTest {

    static final ProductId COFFEE = new ProductId("P-COFFEE");

    Order draftWithCoffee(int qty) {
        Order o = Order.draft(new CustomerId("C1"));
        o.addItem(COFFEE, "挂耳咖啡", Money.cny(5900), qty);
        return o;
    }

    @Test
    void 同一商品合并成一行() {
        Order o = draftWithCoffee(2);
        o.addItem(COFFEE, "挂耳咖啡", Money.cny(5900), 3);
        assertEquals(1, o.lines().size());
        assertEquals(5, o.itemCount());
        assertEquals(Money.cny(29500), o.total());
    }

    @Test
    void 最多二十种商品() {
        Order o = Order.draft(new CustomerId("C1"));
        for (int i = 0; i < 20; i++) {
            o.addItem(new ProductId("P" + i), "商品" + i, Money.cny(100), 1);
        }
        assertThrows(DomainException.class, () -> o.addItem(new ProductId("P20"), "多一个", Money.cny(100), 1));
    }

    @Test
    void 合并后超过九十九件也不行() {
        Order o = draftWithCoffee(60);
        assertThrows(DomainException.class, () -> o.addItem(COFFEE, "挂耳咖啡", Money.cny(5900), 40));
        assertEquals(60, o.itemCount());   // 失败时不能留下改了一半的状态
    }

    @Test
    void 减少数量后优惠自动不超过总额() {
        Order o = draftWithCoffee(2);
        o.applyDiscount(Money.cny(10000));
        o.changeQuantity(COFFEE, 1);
        assertEquals(Money.cny(5900), o.discount());
        assertEquals(Money.zero(), o.payable());
    }

    @Test
    void 下单产生事件且只能提交一次() {
        Order o = draftWithCoffee(1);
        o.place();
        var events = o.pullEvents();
        assertEquals(1, events.size());
        assertInstanceOf(DomainEvent.OrderPlaced.class, events.get(0));
        assertTrue(o.pullEvents().isEmpty());   // 取出后清空，不会重复发布
        assertThrows(DomainException.class, o::place);
    }

    @Test
    void 支付金额必须等于应付且下单后才能付() {
        Order o = draftWithCoffee(1);
        assertThrows(DomainException.class, () -> o.pay(Money.cny(5900)));
        o.place();
        assertThrows(DomainException.class, () -> o.pay(Money.cny(5899)));
        o.pay(Money.cny(5900));
        assertEquals(OrderStatus.PAID, o.status());
    }

    @Test
    void 已支付订单取消要退款() {
        Order o = draftWithCoffee(1);
        o.place();
        o.pay(Money.cny(5900));
        o.pullEvents();
        o.cancel("不想要了");
        var e = (DomainEvent.OrderCancelled) o.pullEvents().get(0);
        assertTrue(e.refundNeeded());
        assertThrows(DomainException.class, () -> o.cancel("再取消"));
    }

    @Test
    void 下单后不能改商品() {
        Order o = draftWithCoffee(1);
        o.place();
        assertThrows(DomainException.class, () -> o.changeQuantity(COFFEE, 2));
        assertThrows(DomainException.class, () -> o.removeItem(COFFEE));
        assertThrows(UnsupportedOperationException.class, () -> o.lines().clear());
    }

    @Test
    void 超过五万元要拆单() {
        Order o = Order.draft(new CustomerId("C1"));
        o.addItem(new ProductId("P-TV"), "电视", Money.cny(3_000_000), 2);
        assertThrows(DomainException.class, o::place);
        assertEquals(OrderStatus.DRAFT, o.status());
    }
}
