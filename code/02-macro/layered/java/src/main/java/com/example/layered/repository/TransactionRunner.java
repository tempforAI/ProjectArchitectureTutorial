package com.example.layered.repository;

import org.springframework.stereotype.Component;

import java.util.HashSet;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.locks.ReentrantLock;
import java.util.function.Supplier;

/**
 * 模拟数据库事务：串行执行，出异常就恢复库存、撤掉新订单。
 * 真实项目里，你只需要在 service 方法上加 @Transactional，由 Spring + 数据库完成这件事。
 * 事务是「数据访问」的技术细节，所以放在 repository 包里。
 */
@Component
public class TransactionRunner {
    private final ReentrantLock lock = new ReentrantLock();
    private final StockRepository stock;
    private final OrderRepository orders;

    public TransactionRunner(StockRepository stock, OrderRepository orders) {
        this.stock = stock;
        this.orders = orders;
    }

    public <T> T inTransaction(Supplier<T> work) {
        lock.lock();
        Map<Long, Integer> stockBefore = stock.snapshot();
        Set<Long> ordersBefore = orders.ids();
        try {
            return work.get();
        } catch (RuntimeException e) {
            System.out.println("  [repository] ROLLBACK");
            stock.restore(stockBefore);
            Set<Long> added = new HashSet<>(orders.ids());
            added.removeAll(ordersBefore);
            orders.delete(added);
            throw e;
        } finally {
            lock.unlock();
        }
    }
}
