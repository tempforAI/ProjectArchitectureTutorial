package com.example.layered.repository;

import org.springframework.stereotype.Repository;

import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

/** 库存表的数据访问。注意：「库存够不够」这种判断不写在这里，写在业务层 */
@Repository
public class StockRepository {
    private final Map<Long, Integer> table = new ConcurrentHashMap<>();

    public StockRepository() {
        reset();
    }

    public void reset() {
        table.clear();
        table.putAll(Map.of(1L, 10, 2L, 5, 3L, 2));
    }

    public int findQuantity(long productId) {
        return table.getOrDefault(productId, 0);
    }

    public void updateQuantity(long productId, int quantity) {
        System.out.println("  [repository] UPDATE stock SET quantity = " + quantity + " WHERE product_id = " + productId);
        table.put(productId, quantity);
    }

    /** 给事务回滚用：拍一张快照、恢复快照 */
    Map<Long, Integer> snapshot() {
        return new HashMap<>(table);
    }

    void restore(Map<Long, Integer> snap) {
        table.putAll(snap);
    }
}
