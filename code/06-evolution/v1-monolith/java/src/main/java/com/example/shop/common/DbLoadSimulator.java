package com.example.shop.common;

import java.util.concurrent.Semaphore;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

/**
 * 模拟「数据库的承载能力」。
 *
 * 真实的商品详情页要查商品、库存、图片、评价汇总好几张表，一次几十毫秒；
 * 数据库的 CPU 和连接数有限，同一时刻只能高效处理有限个这样的查询，多出来的就得排队。
 * H2 内存库太快了，看不出这个效果，所以用「信号量 + 睡眠」把它模拟出来：
 *   - latencyMs：一次重查询耗时多少毫秒
 *   - maxConcurrency：同一时刻最多几个重查询在跑（相当于数据库的处理能力）
 * 理论上限 = maxConcurrency / latency = 10 / 0.03 秒 ≈ 333 次每秒。压测时你会看到 v1 卡在这个数附近。
 */
@Component
public class DbLoadSimulator {
    private final Semaphore permits;
    private final long latencyMs;

    public DbLoadSimulator(@Value("${shop.db-latency-ms}") long latencyMs,
                           @Value("${shop.db-max-concurrency}") int maxConcurrency) {
        this.latencyMs = latencyMs;
        this.permits = new Semaphore(maxConcurrency, true);
    }

    public void heavyQuery() {
        permits.acquireUninterruptibly();     // 数据库忙不过来时，在这里排队
        try {
            Thread.sleep(latencyMs);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        } finally {
            permits.release();
        }
    }
}
