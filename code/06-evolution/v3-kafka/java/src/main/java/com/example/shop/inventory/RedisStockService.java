package com.example.shop.inventory;

import java.util.List;
import java.util.concurrent.atomic.AtomicLong;

import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.DefaultRedisScript;
import org.springframework.stereotype.Service;

/**
 * v2 新增：库存预扣。
 *
 * 下单时先在 Redis 里扣库存（几十微秒），扣成功的请求才去数据库真正扣减和建订单；
 * 扣失败（卖完了）的请求直接返回「库存不足」，根本不碰数据库。
 * 抢购时 30 个人抢 10 件，只有 10 个请求会到达数据库，另外 20 个被 Redis 挡在门外。
 *
 * 数据库仍然是「账本」，Redis 只是「门卫」：
 *   - 最终扣库存还是数据库那条带条件的 UPDATE（InventoryService.deduct），双保险，不会超卖；
 *   - 数据库那一步失败了，要把 Redis 扣掉的加回来（release）；
 *   - 两边万一不一致（比如进程在中间崩了），由定时对账任务以数据库为准修正。
 */
@Service
public class RedisStockService {
    /**
     * 「检查够不够 + 扣减」必须是一个整体，所以写成 Lua 脚本，Redis 执行它时不会插入别的命令。
     * 返回 1 = 扣成功，0 = 库存不够，-1 = Redis 里还没有这个商品的库存（需要先从数据库加载）
     */
    private static final DefaultRedisScript<Long> DEDUCT = new DefaultRedisScript<>("""
            local s = redis.call('GET', KEYS[1])
            if not s then return -1 end
            if tonumber(s) < tonumber(ARGV[1]) then return 0 end
            redis.call('DECRBY', KEYS[1], ARGV[1])
            return 1
            """, Long.class);

    private final StringRedisTemplate redis;
    private final InventoryService db;
    private final AtomicLong rejected = new AtomicLong();

    public RedisStockService(StringRedisTemplate redis, InventoryService db) {
        this.redis = redis;
        this.db = db;
    }

    static String key(long productId) {
        return "stock:" + productId;
    }

    /** 从数据库把库存加载进 Redis（只在 Redis 里还没有时写入，SETNX） */
    public void loadIfAbsent(long productId) {
        redis.opsForValue().setIfAbsent(key(productId), String.valueOf(db.stockOf(productId)));
    }

    /** 以数据库为准，覆盖 Redis 里的库存。只在启动预热时用，见 StockWarmup */
    public void overwriteFromDb(long productId) {
        redis.opsForValue().set(key(productId), String.valueOf(db.stockOf(productId)));
    }

    public boolean tryDeduct(long productId, int quantity) {
        Long r = redis.execute(DEDUCT, List.of(key(productId)), String.valueOf(quantity));
        if (r != null && r == -1) {
            loadIfAbsent(productId);
            r = redis.execute(DEDUCT, List.of(key(productId)), String.valueOf(quantity));
        }
        boolean ok = r != null && r == 1;
        if (!ok) {
            rejected.incrementAndGet();
        }
        return ok;
    }

    /** 补偿：数据库那一步失败了，把 Redis 里预扣的库存加回去 */
    public void release(long productId, int quantity) {
        redis.opsForValue().increment(key(productId), quantity);
    }

    public int stockOf(long productId) {
        String s = redis.opsForValue().get(key(productId));
        if (s == null) {
            loadIfAbsent(productId);
            s = redis.opsForValue().get(key(productId));
        }
        return s == null ? 0 : Integer.parseInt(s);
    }

    public long rejectedCount() {
        return rejected.get();
    }
}
