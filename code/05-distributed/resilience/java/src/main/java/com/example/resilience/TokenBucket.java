package com.example.resilience;

/**
 * 令牌桶：真实时间版（算法讲解见 algorithms/RateLimiterDemo.java）。
 * 单机用；多台机器共享限额要把状态放进 Redis（正文 5.5.3 有 Lua 脚本写法）。
 * 生产上也可以直接用 Guava RateLimiter、Resilience4j RateLimiter、Sentinel。
 */
public class TokenBucket {
    private final int capacity;
    private final double ratePerSecond;
    private double tokens;
    private long lastNanos;

    public TokenBucket(int capacity, double ratePerSecond) {
        this.capacity = capacity;
        this.ratePerSecond = ratePerSecond;
        reset();
    }

    public synchronized void reset() {
        tokens = capacity;
        lastNanos = System.nanoTime();
    }

    /** 多个请求线程同时调用，所以加 synchronized */
    public synchronized boolean tryAcquire() {
        long now = System.nanoTime();
        tokens = Math.min(capacity, tokens + (now - lastNanos) / 1e9 * ratePerSecond);   // 按流逝的时间补令牌
        lastNanos = now;
        if (tokens >= 1) {
            tokens -= 1;
            return true;
        }
        return false;
    }
}
