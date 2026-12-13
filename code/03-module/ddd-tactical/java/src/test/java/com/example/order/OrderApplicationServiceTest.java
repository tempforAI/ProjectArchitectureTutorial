package com.example.order;

import com.example.order.application.OrderApplicationService;
import com.example.order.application.OrderApplicationService.Item;
import com.example.order.domain.Customer;
import com.example.order.domain.DomainEvent;
import com.example.order.domain.DomainException;
import com.example.order.domain.Ids.CustomerId;
import com.example.order.domain.Money;
import com.example.order.domain.PricingService;
import com.example.order.infrastructure.InMemoryCustomerRepository;
import com.example.order.infrastructure.InMemoryOrderRepository;
import com.example.order.infrastructure.RecordingEventPublisher;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertInstanceOf;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

class OrderApplicationServiceTest {

    RecordingEventPublisher events;
    OrderApplicationService app;

    @BeforeEach
    void setUp() {
        var customers = new InMemoryCustomerRepository()
                .add(new Customer(new CustomerId("GOLD"), "金牌", Customer.Level.GOLD))
                .add(new Customer(new CustomerId("NORMAL"), "普通", Customer.Level.NORMAL));
        events = new RecordingEventPublisher(false);
        app = new OrderApplicationService(new InMemoryOrderRepository(), customers, new PricingService(), events);
    }

    @Test
    void 金牌会员满199打95折() {
        String id = app.placeOrder("GOLD", List.of(new Item("P1", "保温杯", 12900, 2))).value();
        assertEquals(Money.cny(24510), app.load(id).payable());   // 258 × 0.95 = 245.10
    }

    @Test
    void 不满199或普通会员没有折扣() {
        String a = app.placeOrder("GOLD", List.of(new Item("P1", "保温杯", 12900, 1))).value();
        String b = app.placeOrder("NORMAL", List.of(new Item("P1", "保温杯", 12900, 2))).value();
        assertEquals(Money.zero(), app.load(a).discount());
        assertEquals(Money.zero(), app.load(b).discount());
    }

    @Test
    void 下单失败时什么都不保存也不发事件() {
        assertThrows(DomainException.class, () -> app.placeOrder("NORMAL", List.of()));
        assertTrue(events.published.isEmpty());
    }

    @Test
    void 完整流程发布三个事件() {
        String id = app.placeOrder("NORMAL", List.of(new Item("P1", "保温杯", 12900, 1))).value();
        app.pay(id, 12900);
        app.cancel(id, "七天无理由");
        assertEquals(3, events.published.size());
        assertInstanceOf(DomainEvent.OrderPaid.class, events.published.get(1));
    }
}
