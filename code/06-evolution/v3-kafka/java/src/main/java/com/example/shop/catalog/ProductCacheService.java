package com.example.shop.catalog;

import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;

import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Service;

import com.example.shop.common.DbLoadSimulator;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;

/**
 * v2 新增：商品信息缓存（Cache-Aside，旁路缓存）。
 *
 * 读：先查 Redis，命中就返回；没命中再查数据库，并把结果写回 Redis（带过期时间）。
 * 写：先改数据库，再删缓存（见 ProductService.update）。
 *
 * 注意缓存的是「商品信息」，不含库存。库存每卖一件就变，放进同一个缓存里，
 * 缓存会被不停地删掉重建，命中率会很低。库存单独放在 Redis 的另一个 key 里（RedisStockService）。
 * 这就是 6.1 节把商品表和库存表分开的回报。
 *
 * 缓存三大问题的对策（详见第 4 章 4.1 节）：
 *   - 雪崩：过期时间 = 10 分钟 + 0~2 分钟随机数，避免大量 key 同时过期
 *   - 穿透：数据库里没有的商品，也缓存一个「空值」1 分钟
 *   - 击穿：热点 key 过期瞬间的并发重建，4.1 节的代码演示了互斥锁，这里为了聚焦没有重复实现
 */
@Service
public class ProductCacheService {
    public record Lookup(Product product, String source) {
    }

    private static final long TTL_SECONDS = 600;
    private static final long TTL_JITTER = 120;
    private static final long NULL_TTL_SECONDS = 60;
    private static final String NULL_MARKER = "__NULL__";

    private final StringRedisTemplate redis;
    private final ProductRepository repo;
    private final DbLoadSimulator dbLoad;
    private final ObjectMapper json = new ObjectMapper();
    private final AtomicLong dbQueries = new AtomicLong();

    public ProductCacheService(StringRedisTemplate redis, ProductRepository repo, DbLoadSimulator dbLoad) {
        this.redis = redis;
        this.repo = repo;
        this.dbLoad = dbLoad;
    }

    static String key(long id) {
        return "product:info:" + id;
    }

    public Lookup get(long id, boolean useCache) {
        if (!useCache) {                         // 压测对比用：?nocache=true 时绕过缓存，相当于 v1
            return new Lookup(loadFromDb(id), "db");
        }
        String cached = redis.opsForValue().get(key(id));
        if (NULL_MARKER.equals(cached)) {
            return new Lookup(null, "cache(null)");
        }
        if (cached != null) {
            return new Lookup(fromJson(cached), "cache");
        }
        Product p = loadFromDb(id);
        if (p == null) {
            redis.opsForValue().set(key(id), NULL_MARKER, NULL_TTL_SECONDS, TimeUnit.SECONDS);      // 防穿透
        } else {
            long ttl = TTL_SECONDS + ThreadLocalRandom.current().nextLong(TTL_JITTER + 1);         // 防雪崩
            redis.opsForValue().set(key(id), toJson(p), ttl, TimeUnit.SECONDS);
        }
        return new Lookup(p, "db");
    }

    public void evict(long id) {
        redis.delete(key(id));
    }

    public long dbQueries() {
        return dbQueries.get();
    }

    private Product loadFromDb(long id) {
        dbQueries.incrementAndGet();
        dbLoad.heavyQuery();            // 商品详情是「重查询」：模拟 30 毫秒、数据库同时最多 10 个
        return repo.find(id).orElse(null);
    }

    private String toJson(Product p) {
        try {
            return json.writeValueAsString(p);
        } catch (JsonProcessingException e) {
            throw new IllegalStateException(e);
        }
    }

    private Product fromJson(String s) {
        try {
            return json.readValue(s, Product.class);
        } catch (JsonProcessingException e) {
            throw new IllegalStateException(e);
        }
    }
}
