package com.example.redisdemo;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Service;

import java.time.Duration;
import java.util.Optional;
import java.util.concurrent.ThreadLocalRandom;

/**
 * 缓存：Cache-Aside（旁路缓存）+ 防穿透 + 防击穿 + 防雪崩
 */
@Service
public class ProductCacheService {

    private static final long CACHE_TTL_SECONDS = 600;   // 正常数据缓存 10 分钟
    private static final long CACHE_TTL_JITTER = 120;    // 再随机加 0~120 秒，防止大量 key 同时过期（防雪崩）
    private static final long NULL_TTL_SECONDS = 60;     // 「不存在」的结果也缓存 1 分钟（防穿透）
    private static final String NULL_MARKER = "__NULL__"; // 用一个特殊字符串表示「数据库里没有」
    private static final Duration LOCK_TTL = Duration.ofSeconds(3); // 重建缓存的互斥锁最多持有 3 秒（防击穿）

    /** 查询结果：商品（可能为空）+ 数据来源（cache / db / ...），来源用于在接口里展示 */
    public record Lookup(Optional<Product> product, String source) {}

    private final StringRedisTemplate redis;
    private final SlowDatabase db;
    private final RedisLock lock;
    private final ObjectMapper json;

    public ProductCacheService(StringRedisTemplate redis, SlowDatabase db, RedisLock lock, ObjectMapper json) {
        this.redis = redis;
        this.db = db;
        this.lock = lock;
        this.json = json;
    }

    static String productKey(long id) {
        return "product:" + id;
    }

    /**
     * @param mutex 是否启用互斥锁。传 false 用来对比演示「缓存击穿」：缓存失效瞬间所有请求都会冲向数据库。
     */
    public Lookup getProduct(long id, boolean mutex) {
        String key = productKey(id);

        // 第一步：先查缓存
        Lookup cached = readCache(key, "cache");
        if (cached != null) return cached;

        if (!mutex) { // 不加锁的「朴素」写法：每个没命中缓存的请求都去查数据库
            Optional<Product> product = db.findProduct(id);
            saveToCache(key, product);
            return new Lookup(product, "db");
        }

        // 第二步：缓存没命中。只允许一个请求去查数据库，其余请求等它把缓存填好（防击穿）
        String lockKey = "lock:" + key;
        for (int i = 0; i < 60; i++) { // 最多等大约 3 秒
            Optional<String> token = lock.tryLock(lockKey, LOCK_TTL);
            if (token.isPresent()) {
                try {
                    // 拿到锁之后再查一次缓存：可能在我们等锁的时候，别人已经把缓存填好了
                    Lookup again = readCache(key, "cache");
                    if (again != null) return again;

                    Optional<Product> product = db.findProduct(id); // 慢查询，200ms
                    saveToCache(key, product);
                    return new Lookup(product, "db");
                } finally {
                    lock.unlock(lockKey, token.get());
                }
            }
            // 没抢到锁：说明别人正在查数据库，稍等一下再看缓存
            sleep(50);
            Lookup waited = readCache(key, "cache(waited)");
            if (waited != null) return waited;
        }
        // 等太久了（极少发生），降级为直接查数据库
        return new Lookup(db.findProduct(id), "db(fallback)");
    }

    /** 更新数据：先改数据库，再删缓存（而不是更新缓存）。原因见正文。 */
    public boolean updateProduct(long id, String name, double price) {
        boolean ok = db.updateProduct(id, name, price);
        if (ok) redis.delete(productKey(id));
        return ok;
    }

    public void evict(long id) {
        redis.delete(productKey(id));
    }

    /** 读缓存：没有返回 null；有「空值标记」返回空商品；否则反序列化成商品 */
    private Lookup readCache(String key, String source) {
        String value = redis.opsForValue().get(key);
        if (value == null) return null;
        if (NULL_MARKER.equals(value)) return new Lookup(Optional.empty(), source.replace("cache", "cache(null)"));
        try {
            return new Lookup(Optional.of(json.readValue(value, Product.class)), source);
        } catch (JsonProcessingException e) {
            redis.delete(key); // 缓存内容坏了就删掉，下次重新从数据库加载
            return null;
        }
    }

    private void saveToCache(String key, Optional<Product> product) {
        if (product.isEmpty()) {
            redis.opsForValue().set(key, NULL_MARKER, Duration.ofSeconds(NULL_TTL_SECONDS));     // 防穿透
            return;
        }
        long ttl = CACHE_TTL_SECONDS + ThreadLocalRandom.current().nextLong(CACHE_TTL_JITTER + 1); // 防雪崩
        try {
            redis.opsForValue().set(key, json.writeValueAsString(product.get()), Duration.ofSeconds(ttl));
        } catch (JsonProcessingException e) {
            throw new IllegalStateException(e);
        }
    }

    private static void sleep(long ms) {
        try {
            Thread.sleep(ms);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }
}
