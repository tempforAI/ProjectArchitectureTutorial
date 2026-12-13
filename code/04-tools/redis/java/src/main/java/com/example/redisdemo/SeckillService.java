package com.example.redisdemo;

import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.DefaultRedisScript;
import org.springframework.stereotype.Service;

import java.util.List;

/**
 * 秒杀扣库存：用 Lua 脚本把「检查是否买过 + 检查库存 + 扣库存 + 记录买家」变成一个不可分割的动作。
 * Redis 执行 Lua 脚本时不会穿插执行其他命令，所以不会出现两个人同时看到「还剩 1 件」然后都扣成功的超卖问题。
 */
@Service
public class SeckillService {

    private static final DefaultRedisScript<Long> SECKILL_SCRIPT = new DefaultRedisScript<>("""
            -- KEYS[1] = 库存 key，KEYS[2] = 已购买用户集合 key，ARGV[1] = 用户 id
            if redis.call('SISMEMBER', KEYS[2], ARGV[1]) == 1 then
                return -1   -- 这个用户已经买过了（一人限购一件）
            end
            local stock = tonumber(redis.call('GET', KEYS[1]) or '0')
            if stock <= 0 then
                return 0    -- 卖完了
            end
            redis.call('DECR', KEYS[1])
            redis.call('SADD', KEYS[2], ARGV[1])
            return 1        -- 抢购成功
            """, Long.class);

    private final StringRedisTemplate redis;

    public SeckillService(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public void init(long productId, int stock) {
        redis.opsForValue().set(stockKey(productId), String.valueOf(stock));
        redis.delete(buyersKey(productId));
    }

    /** 返回 1=成功，0=售罄，-1=重复购买 */
    public long buy(long productId, String userId) {
        Long r = redis.execute(SECKILL_SCRIPT, List.of(stockKey(productId), buyersKey(productId)), userId);
        return r == null ? 0 : r;
    }

    public long stockLeft(long productId) {
        String v = redis.opsForValue().get(stockKey(productId));
        return v == null ? 0 : Long.parseLong(v);
    }

    private static String stockKey(long id) { return "seckill:stock:" + id; }

    private static String buyersKey(long id) { return "seckill:buyers:" + id; }
}
