package com.example.order.infrastructure;

import com.example.order.domain.Ids.OrderId;
import com.example.order.domain.Order;
import com.example.order.domain.OrderRepository;

import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

/**
 * 仓储的内存实现，演示和测试用。
 * 换成数据库时，新写一个 JdbcOrderRepository（一个事务里写 orders 表和 order_lines 表），领域层一行不用改。
 */
public class InMemoryOrderRepository implements OrderRepository {

    private final Map<OrderId, Order> store = new HashMap<>();

    @Override
    public void save(Order order) {
        store.put(order.id(), order);
    }

    @Override
    public Optional<Order> findById(OrderId id) {
        return Optional.ofNullable(store.get(id));
    }
}
