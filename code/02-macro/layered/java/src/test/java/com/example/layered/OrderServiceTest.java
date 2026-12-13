package com.example.layered;

import com.example.layered.domain.BusinessException;
import com.example.layered.domain.Order;
import com.example.layered.repository.OrderRepository;
import com.example.layered.repository.ProductRepository;
import com.example.layered.repository.StockRepository;
import com.example.layered.repository.TransactionRunner;
import com.example.layered.service.NotificationService;
import com.example.layered.service.OrderService;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import java.util.List;

import static org.junit.jupiter.api.Assertions.*;

/**
 * 分层的一个直接好处：业务层可以脱离 HTTP 单独测试。
 * 这里没有启动 Spring、没有发 HTTP 请求，直接 new 出对象调用 placeOrder，毫秒级跑完。
 */
class OrderServiceTest {
    private StockRepository stock;
    private OrderService service;

    @BeforeEach
    void setUp() {
        stock = new StockRepository();
        OrderRepository orders = new OrderRepository();
        service = new OrderService(new ProductRepository(), stock, orders, new TransactionRunner(stock, orders),
                new NotificationService());
    }

    @Test
    void 满300减30() {
        Order o = service.placeOrder("u1", List.of(new OrderService.Item(1, 2)));
        assertEquals(598, o.amount());
        assertEquals(30, o.discount());
        assertEquals(568, o.total());
        assertEquals(8, stock.findQuantity(1));
    }

    @Test
    void 不满300不减() {
        Order o = service.placeOrder("u1", List.of(new OrderService.Item(2, 1)));
        assertEquals(0, o.discount());
        assertEquals(99, o.total());
    }

    @Test
    void 库存不足时整单回滚() {
        BusinessException e = assertThrows(BusinessException.class, () -> service.placeOrder("u1",
                List.of(new OrderService.Item(2, 1), new OrderService.Item(3, 5))));
        assertEquals(BusinessException.Kind.CONFLICT, e.kind());
        assertEquals(5, stock.findQuantity(2), "鼠标的库存应该被回滚");
    }
}
