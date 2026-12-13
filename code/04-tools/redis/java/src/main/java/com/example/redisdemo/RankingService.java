package com.example.redisdemo;

import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.ZSetOperations;
import org.springframework.stereotype.Service;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Set;

/** 计数器 + 排行榜 */
@Service
public class RankingService {

    private static final String RANKING_KEY = "ranking:views";
    private final StringRedisTemplate redis;

    public RankingService(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public long view(long productId) {
        // INCR 是原子操作：就算一万个人同时访问，也不会少算
        Long views = redis.opsForValue().increment("views:" + productId);
        // Sorted Set：成员是商品 id，分数是浏览量，Redis 自动按分数排序
        redis.opsForZSet().incrementScore(RANKING_KEY, String.valueOf(productId), 1);
        return views == null ? 0 : views;
    }

    public List<Map<String, Object>> top(int n) {
        Set<ZSetOperations.TypedTuple<String>> rows = redis.opsForZSet().reverseRangeWithScores(RANKING_KEY, 0, n - 1);
        List<Map<String, Object>> result = new ArrayList<>();
        int rank = 1;
        if (rows != null) {
            for (ZSetOperations.TypedTuple<String> row : rows) {
                result.add(Map.of(
                        "rank", rank++,
                        "productId", Long.parseLong(row.getValue()),
                        "views", row.getScore() == null ? 0 : row.getScore().longValue()));
            }
        }
        return result;
    }
}
