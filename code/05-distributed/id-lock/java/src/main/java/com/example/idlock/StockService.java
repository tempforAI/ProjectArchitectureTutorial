package com.example.idlock;

import org.apache.curator.framework.CuratorFramework;
import org.apache.curator.framework.recipes.locks.InterProcessMutex;
import org.redisson.api.RLock;
import org.redisson.api.RedissonClient;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Service;

import java.util.concurrent.TimeUnit;

/** 秒杀扣库存：不加锁 / Redisson 锁 / ZooKeeper（Curator）锁 */
@Service
public class StockService {
    static final String STOCK = "java:stock", SOLD = "java:sold";
    static final String STOCK_LOCK_KEY = "java:lock:stock";
    static final String ZK_LOCK_PATH = "/id-lock/java-locks/stock";

    private final StringRedisTemplate redis;
    private final RedissonClient redisson;
    private final InterProcessMutex zkLock;

    public StockService(StringRedisTemplate redis, RedissonClient redisson, CuratorFramework curator) {
        this.redis = redis;
        this.redisson = redisson;
        // Curator 的 InterProcessMutex：在 ZK_LOCK_PATH 下建临时顺序节点，序号最小的拿到锁，其他的监听前一个节点
        this.zkLock = new InterProcessMutex(curator, ZK_LOCK_PATH);
    }

    public void reset() {
        redis.opsForValue().set(STOCK, "10");
        redis.opsForValue().set(SOLD, "0");
        redis.delete(STOCK_LOCK_KEY);
    }

    public long stock() {
        String v = redis.opsForValue().get(STOCK);
        return v == null ? 0 : Long.parseLong(v);
    }

    public long sold() {
        String v = redis.opsForValue().get(SOLD);
        return v == null ? 0 : Long.parseLong(v);
    }

    /** 「先读再写」的扣库存：读和写之间有业务耗时，不加锁时别人会读到同样的库存 */
    private boolean buyOnce() throws InterruptedException {
        long left = stock();
        Thread.sleep(50);                    // 模拟查用户、算价格、风控……
        if (left <= 0) return false;
        redis.opsForValue().set(STOCK, String.valueOf(left - 1));
        redis.opsForValue().increment(SOLD);
        return true;
    }

    public Boolean buyWithoutLock() throws InterruptedException {
        return buyOnce();
    }

    public Boolean buyWithRedisson() throws InterruptedException {
        RLock lock = redisson.getLock(STOCK_LOCK_KEY);
        // 只传等待时间、不传租期：Redisson 默认租期 30 秒，并启动看门狗每 10 秒续期
        if (!lock.tryLock(5, TimeUnit.SECONDS)) return null;
        try {
            return buyOnce();
        } finally {
            lock.unlock();                  // Redisson 内部也是 Lua 脚本：只释放自己线程加的锁
        }
    }

    public Boolean buyWithZooKeeper() throws Exception {
        if (!zkLock.acquire(5, TimeUnit.SECONDS)) return null;
        try {
            return buyOnce();
        } finally {
            zkLock.release();
        }
    }
}
