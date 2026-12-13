package com.example.idempotency;

import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Service;

import java.time.Duration;
import java.util.UUID;

/**
 * 2. Token 机制：进入下单页时先领一个一次性令牌，提交时「删除成功」才算数。
 */
@Service
public class TokenService {
    private static final Duration TOKEN_TTL = Duration.ofMinutes(5);   // 令牌 5 分钟内有效
    private final StringRedisTemplate redis;

    public TokenService(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public String issue() {
        String token = UUID.randomUUID().toString().replace("-", "");
        redis.opsForValue().set("order-token:" + token, "1", TOKEN_TTL);
        return token;
    }

    /**
     * 消费令牌。DEL 是原子的：同一个令牌，并发再多，也只有一个请求能删成功（返回 true）。
     * 注意不能写成「先 GET 看看在不在，再 DEL」：两步之间会被别的请求插队。
     */
    public boolean consume(String token) {
        return Boolean.TRUE.equals(redis.delete("order-token:" + token));
    }

    public void clear() {
        var keys = redis.keys("order-token:*");   // 演示用；生产环境不要用 KEYS
        if (keys != null && !keys.isEmpty()) redis.delete(keys);
    }
}
