package com.example.redisdemo;

import org.springframework.stereotype.Component;

import java.util.Map;
import java.util.Optional;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;

/**
 * 一个故意很慢的「数据库」。
 *
 * 真实项目里这里会是 MySQL / PostgreSQL。为了让范例一条命令就能跑起来，
 * 并且让「缓存到底快了多少」一眼可见，这里用内存 Map 模拟，每次查询固定耗时 200 毫秒，
 * 并统计被查询的总次数。
 */
@Component
public class SlowDatabase {

    private static final long QUERY_DELAY_MS = 200;

    /** 只有 id 1~20 的商品存在；查 id 999 之类的会返回空，用来演示「缓存穿透」 */
    private final Map<Long, Product> products = new ConcurrentHashMap<>();
    private final AtomicInteger queryCount = new AtomicInteger();

    public SlowDatabase() {
        for (long i = 1; i <= 20; i++) {
            products.put(i, new Product(i, "商品" + i, Math.round(9.9 * i * 100) / 100.0));
        }
    }

    public Optional<Product> findProduct(long id) {
        queryCount.incrementAndGet();
        sleep();
        return Optional.ofNullable(products.get(id));
    }

    public boolean updateProduct(long id, String name, double price) {
        queryCount.incrementAndGet();
        sleep();
        return products.computeIfPresent(id, (k, old) -> new Product(id, name, price)) != null;
    }

    public int getQueryCount() { return queryCount.get(); }

    public void resetQueryCount() { queryCount.set(0); }

    private static void sleep() {
        try {
            Thread.sleep(QUERY_DELAY_MS);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }
}
