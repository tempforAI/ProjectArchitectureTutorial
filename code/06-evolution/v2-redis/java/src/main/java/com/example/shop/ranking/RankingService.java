package com.example.shop.ranking;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.ZSetOperations.TypedTuple;
import org.springframework.stereotype.Service;

import com.example.shop.catalog.ProductCacheService;

/**
 * v2 新增：热销排行榜。
 *
 * 用数据库做：每次都 SELECT product_id, SUM(quantity) ... GROUP BY ... ORDER BY ... LIMIT 5，
 * 订单越多越慢，而且首页每个访客都要看一次。
 * 用 Redis 的 Sorted Set（有序集合）：每卖出一件 ZINCRBY 加分，取前几名 ZREVRANGE，
 * 不管有多少订单都是毫秒级。
 */
@Service
public class RankingService {
    private static final String KEY = "rank:sales";

    private final StringRedisTemplate redis;
    private final ProductCacheService products;

    public RankingService(StringRedisTemplate redis, ProductCacheService products) {
        this.redis = redis;
        this.products = products;
    }

    /** 支付成功后调用：这个商品的销量 + quantity */
    public void recordSale(long productId, int quantity) {
        redis.opsForZSet().incrementScore(KEY, String.valueOf(productId), quantity);
    }

    public List<Map<String, Object>> top(int n) {
        Set<TypedTuple<String>> rows = redis.opsForZSet().reverseRangeWithScores(KEY, 0, n - 1);
        List<Map<String, Object>> out = new ArrayList<>();
        if (rows == null) {
            return out;
        }
        int rank = 1;
        for (TypedTuple<String> t : rows) {
            long id = Long.parseLong(t.getValue());
            Map<String, Object> m = new LinkedHashMap<>();
            m.put("rank", rank++);
            m.put("productId", id);
            ProductCacheService.Lookup p = products.get(id, true);      // 商品名也走缓存，排行榜不碰数据库
            m.put("name", p.product() == null ? "?" : p.product().name());
            m.put("sold", t.getScore() == null ? 0 : t.getScore().intValue());
            out.add(m);
        }
        return out;
    }
}
