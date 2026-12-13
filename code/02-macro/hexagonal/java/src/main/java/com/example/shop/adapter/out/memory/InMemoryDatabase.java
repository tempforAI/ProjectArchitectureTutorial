package com.example.shop.adapter.out.memory;

import com.example.shop.application.port.out.Transactions;
import com.example.shop.domain.Order;
import com.example.shop.domain.Product;

import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.concurrent.locks.ReentrantLock;
import java.util.function.Supplier;

/**
 * 内存版「数据库」：三个内存仓储共用这份数据，并且它自己实现了事务端口。
 * 用途：开发初期没有数据库时先跑起来；单元测试里替代真数据库，毫秒级跑完。
 */
public class InMemoryDatabase implements Transactions {
    final Map<Long, Product> products = new TreeMap<>();
    final Map<Long, Integer> stock = new HashMap<>();
    final Map<Long, Order> orders = new TreeMap<>();
    long nextOrderId = 1;
    private final ReentrantLock lock = new ReentrantLock(true);   // 同一时刻只允许一个事务，避免超卖

    public InMemoryDatabase() {
        reset();
    }

    /** 演示用：恢复初始数据 */
    public synchronized void reset() {
        products.clear();
        stock.clear();
        orders.clear();
        nextOrderId = 1;
        for (Product p : List.of(new Product(1, "机械键盘", 299), new Product(2, "无线鼠标", 99),
                new Product(3, "显示器", 1299))) {
            products.put(p.id(), p);
        }
        stock.putAll(Map.of(1L, 10, 2L, 5, 3L, 2));
    }

    @Override
    public <T> T inTransaction(Supplier<T> work) {
        lock.lock();
        Map<Long, Integer> stockSnapshot;
        Map<Long, Order> orderSnapshot;
        long idSnapshot;
        synchronized (this) {   // 先拍个快照；业务抛异常就恢复快照，模拟数据库的回滚
            stockSnapshot = new HashMap<>(stock);
            orderSnapshot = new TreeMap<>(orders);
            idSnapshot = nextOrderId;
        }
        try {
            return work.get();
        } catch (RuntimeException e) {
            synchronized (this) {
                stock.clear();
                stock.putAll(stockSnapshot);
                orders.clear();
                orders.putAll(orderSnapshot);
                nextOrderId = idSnapshot;
            }
            throw e;
        } finally {
            lock.unlock();
        }
    }
}
