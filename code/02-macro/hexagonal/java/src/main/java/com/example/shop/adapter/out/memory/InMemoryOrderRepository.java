package com.example.shop.adapter.out.memory;

import com.example.shop.application.port.out.OrderRepository;
import com.example.shop.domain.Order;

import java.util.Optional;

/** 出站适配器：订单存在内存 Map 里，id 用自增计数器 */
public class InMemoryOrderRepository implements OrderRepository {
    private final InMemoryDatabase db;

    public InMemoryOrderRepository(InMemoryDatabase db) {
        this.db = db;
    }

    @Override
    public Order save(Order order) {
        synchronized (db) {
            Order saved = order.withId(db.nextOrderId++);
            db.orders.put(saved.id(), saved);
            return saved;
        }
    }

    @Override
    public Optional<Order> findById(long id) {
        synchronized (db) {
            return Optional.ofNullable(db.orders.get(id));
        }
    }
}
