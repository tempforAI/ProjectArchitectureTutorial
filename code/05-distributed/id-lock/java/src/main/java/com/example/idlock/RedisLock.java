package com.example.idlock;

import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.DefaultRedisScript;

import java.time.Duration;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;

/** 手写 Redis 分布式锁：SET NX PX 加锁 + 看门狗续期 + Lua 脚本释放。生产上直接用 Redisson 的 RLock */
public class RedisLock {
    // 释放：只有锁的值还是自己的令牌，才删除。判断和删除必须在一个 Lua 脚本里，保证原子
    private static final DefaultRedisScript<Long> RELEASE = new DefaultRedisScript<>("""
            if redis.call('get', KEYS[1]) == ARGV[1] then
                return redis.call('del', KEYS[1])
            end
            return 0
            """, Long.class);
    // 续期：同样先确认锁还是自己的
    private static final DefaultRedisScript<Long> RENEW = new DefaultRedisScript<>("""
            if redis.call('get', KEYS[1]) == ARGV[1] then
                return redis.call('pexpire', KEYS[1], ARGV[2])
            end
            return 0
            """, Long.class);
    private static final ScheduledExecutorService WATCHDOG = Executors.newScheduledThreadPool(2);

    private final StringRedisTemplate redis;
    private final String key;
    private final long ttlMs;
    private final boolean watchdog;
    private final String token = UUID.randomUUID().toString();   // 每次加锁一个唯一令牌，用来认出「这把锁是不是我的」
    private ScheduledFuture<?> renewTask;

    public RedisLock(StringRedisTemplate redis, String key, long ttlMs, boolean watchdog) {
        this.redis = redis;
        this.key = key;
        this.ttlMs = ttlMs;
        this.watchdog = watchdog;
    }

    public boolean tryLock(long waitMs) throws InterruptedException {
        long deadline = System.currentTimeMillis() + waitMs;
        while (true) {
            // SET key token NX PX ttl：不存在才设置，并且一条命令同时带上过期时间
            Boolean ok = redis.opsForValue().setIfAbsent(key, token, Duration.ofMillis(ttlMs));
            if (Boolean.TRUE.equals(ok)) {
                if (watchdog) startWatchdog();
                return true;
            }
            if (System.currentTimeMillis() >= deadline) return false;
            Thread.sleep(20);
        }
    }

    private void startWatchdog() {
        // 每过 ttl 的三分之一续一次期：业务还在跑，锁就不会过期；进程挂了，没人续期，锁到期自动释放
        long period = ttlMs / 3;
        renewTask = WATCHDOG.scheduleAtFixedRate(() -> {
            Long renewed = redis.execute(RENEW, List.of(key), token, String.valueOf(ttlMs));
            if (renewed == null || renewed == 0) renewTask.cancel(false);   // 锁已经不是自己的了，别再续
        }, period, period, TimeUnit.MILLISECONDS);
    }

    private void stopWatchdog() {
        if (renewTask != null) renewTask.cancel(false);
    }

    /** 正确的释放：Lua 脚本比对令牌再删 */
    public boolean unlock() {
        stopWatchdog();
        Long n = redis.execute(RELEASE, List.of(key), token);
        return n != null && n > 0;
    }

    /** 错误的释放：直接 DEL，不管锁现在是谁的 */
    public boolean unsafeUnlock() {
        stopWatchdog();
        return Boolean.TRUE.equals(redis.delete(key));
    }
}
