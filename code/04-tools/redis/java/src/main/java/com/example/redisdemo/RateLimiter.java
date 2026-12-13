package com.example.redisdemo;

import org.springframework.dao.DataAccessException;
import org.springframework.data.redis.core.RedisOperations;
import org.springframework.data.redis.core.SessionCallback;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Component;

import java.time.Duration;
import java.util.List;

/** 固定窗口限流：每个 IP 每 10 秒最多 5 次 */
@Component
public class RateLimiter {

    public static final int LIMIT = 5;
    public static final int WINDOW_SECONDS = 10;

    private final StringRedisTemplate redis;

    public RateLimiter(StringRedisTemplate redis) {
        this.redis = redis;
    }

    /** 返回当前窗口内的第几次请求 */
    public long hit(String clientId) {
        long window = System.currentTimeMillis() / 1000 / WINDOW_SECONDS;
        String key = "rate:" + clientId + ":" + window;
        // MULTI/EXEC 事务：计数 +1，并给 key 设过期时间（窗口结束后自动清理），两条命令一起执行
        List<Object> results = redis.execute(new SessionCallback<>() {
            @Override
            @SuppressWarnings("unchecked")
            public List<Object> execute(RedisOperations operations) throws DataAccessException {
                operations.multi();
                operations.opsForValue().increment(key);
                operations.expire(key, Duration.ofSeconds(WINDOW_SECONDS));
                return operations.exec();
            }
        });
        return results == null || results.isEmpty() ? 0 : (Long) results.get(0);
    }
}
