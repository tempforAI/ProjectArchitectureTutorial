package com.example.layered.repository;

import com.example.layered.domain.Order;
import com.example.layered.domain.OrderLine;
import org.springframework.stereotype.Repository;

import java.util.*;
import java.util.concurrent.atomic.AtomicLong;

@Repository
public class OrderRepository {
    private final Map<Long, Order> table = Collections.synchronizedMap(new LinkedHashMap<>());
    private final AtomicLong seq = new AtomicLong();

    public void reset() {
        table.clear();
        seq.set(0);
    }

    /** 相当于 INSERT INTO orders ...，由数据库生成自增 id */
    public Order insert(String userId, List<OrderLine> lines, int amount, int discount) {
        long id = seq.incrementAndGet();
        Order o = new Order(id, userId, lines, amount, discount, amount - discount, "CREATED");
        System.out.println("  [repository] INSERT INTO orders (id, user_id, total) VALUES (" + id + ", '" + userId
                + "', " + o.total() + ")");
        table.put(id, o);
        return o;
    }

    public Optional<Order> findById(long id) {
        return Optional.ofNullable(table.get(id));
    }

    void delete(Set<Long> ids) {
        table.keySet().removeAll(ids);
    }

    Set<Long> ids() {
        return new HashSet<>(table.keySet());
    }
}
