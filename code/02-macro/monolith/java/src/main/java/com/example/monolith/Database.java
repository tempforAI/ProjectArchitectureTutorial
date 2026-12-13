package com.example.monolith;

import org.springframework.stereotype.Component;

import java.util.*;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.locks.ReentrantLock;
import java.util.function.Supplier;

/**
 * 一个放在内存里的「数据库」，让例子不依赖 MySQL 也能跑。
 *
 * 单体最典型的特征之一：所有功能共用这一个数据库。
 * 为了让「共用」的后果看得见，这里用一把锁模拟数据库的表锁：
 * 谁拿着锁，别人就只能等（真实世界里，一条慢 SQL 锁住了表，其他功能也会一起变慢）。
 */
@Component
public class Database {

    public record Product(long id, String name, int price) {}

    public record OrderLine(long productId, String name, int price, int quantity) {}

    public record Order(long id, String userId, List<OrderLine> lines, int amount, int discount, int total,
                        String status) {}

    public final Map<Long, Product> products = new LinkedHashMap<>();
    public final Map<Long, Integer> stock = new java.util.concurrent.ConcurrentHashMap<>();
    public final Map<Long, Order> orders = Collections.synchronizedMap(new LinkedHashMap<>());
    public final List<String> notifications = new java.util.concurrent.CopyOnWriteArrayList<>();
    public final AtomicLong orderSeq = new AtomicLong();

    /** 模拟数据库锁：同一时刻只允许一个「事务」操作数据 */
    private final ReentrantLock lock = new ReentrantLock(true);

    public Database() {
        reset();
    }

    public synchronized void reset() {
        products.clear();
        stock.clear();
        orders.clear();
        notifications.clear();
        orderSeq.set(0);
        add(new Product(1, "机械键盘", 299), 10);
        add(new Product(2, "无线鼠标", 99), 5);
        add(new Product(3, "显示器", 1299), 2);
    }

    private void add(Product p, int qty) {
        products.put(p.id(), p);
        stock.put(p.id(), qty);
    }

    /**
     * 在一个「事务」里执行：拿到锁才能执行；中途抛异常，就把库存恢复成执行前的样子（回滚）。
     * 真实项目里这就是 Spring 的 @Transactional + 数据库事务。
     */
    public <T> T inTransaction(Supplier<T> work) {
        lock.lock();
        Map<Long, Integer> stockBefore = new HashMap<>(stock);
        Set<Long> ordersBefore = new HashSet<>(orders.keySet());
        int notifySize = notifications.size();
        try {
            return work.get();
        } catch (RuntimeException e) {
            stock.putAll(stockBefore);                        // 库存恢复原样
            orders.keySet().retainAll(ordersBefore);          // 新写的订单撤掉
            while (notifications.size() > notifySize) notifications.remove(notifications.size() - 1);
            throw e;
        } finally {
            lock.unlock();
        }
    }
}
