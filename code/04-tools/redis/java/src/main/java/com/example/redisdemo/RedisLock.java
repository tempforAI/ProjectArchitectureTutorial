package com.example.redisdemo;

import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.DefaultRedisScript;
import org.springframework.stereotype.Component;

import java.time.Duration;
import java.util.List;
import java.util.Optional;
import java.util.UUID;

/**
 * 最简单、但正确的 Redis 分布式锁。
 *
 * 加锁：SET key 唯一值 NX PX 过期毫秒
 *   - NX：只有 key 不存在时才设置成功，保证同一时刻只有一个人拿到锁
 *   - PX：自动过期，防止拿锁的程序崩溃后锁永远不释放（死锁）
 *   - 唯一值：解锁时用来确认「这把锁是我的」
 *
 * 解锁：用 Lua 脚本「先比较值，相等才删除」，两步合成一个原子操作，防止误删别人的锁。
 *
 * 生产环境更推荐 Redisson，它额外解决了「业务还没做完锁就过期了」（自动续期，俗称看门狗）等问题。
 */
@Component
public class RedisLock {

    private static final DefaultRedisScript<Long> RELEASE_SCRIPT = new DefaultRedisScript<>("""
            if redis.call('GET', KEYS[1]) == ARGV[1] then
                return redis.call('DEL', KEYS[1])
            end
            return 0
            """, Long.class);

    private final StringRedisTemplate redis;

    public RedisLock(StringRedisTemplate redis) {
        this.redis = redis;
    }

    /** 尝试加锁，成功时返回这把锁的唯一值（解锁时要用），失败返回空。 */
    public Optional<String> tryLock(String key, Duration ttl) {
        String token = UUID.randomUUID().toString();
        Boolean ok = redis.opsForValue().setIfAbsent(key, token, ttl);
        return Boolean.TRUE.equals(ok) ? Optional.of(token) : Optional.empty();
    }

    public void unlock(String key, String token) {
        redis.execute(RELEASE_SCRIPT, List.of(key), token);
    }
}
