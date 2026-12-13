package com.example.redisdemo;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

/**
 * Redis 实战范例（Java / Spring Boot 3 版）
 *
 * 对应正文：chapters/04-tools/01-redis.md
 *
 * 演示 Redis 最常见的五种用法：
 * 1. 缓存（Cache-Aside）以及缓存三大问题的解决：穿透、击穿、雪崩  → ProductCacheService
 * 2. 计数器 + 排行榜（String INCR + Sorted Set）                → RankingService
 * 3. 秒杀扣库存（Lua 脚本保证原子性）                            → SeckillService
 * 4. 分布式锁（SET NX PX + 唯一值 + Lua 安全释放）               → RedisLock / OrderPayService
 * 5. 限流（固定窗口计数器）                                      → RateLimiter
 */
@SpringBootApplication
public class RedisDemoApplication {
    public static void main(String[] args) {
        SpringApplication.run(RedisDemoApplication.class, args);
    }
}
