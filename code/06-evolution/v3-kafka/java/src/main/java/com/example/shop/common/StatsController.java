package com.example.shop.common;

import java.util.Map;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

import com.example.shop.catalog.ProductCacheService;
import com.example.shop.fulfillment.IdempotentRunner;
import com.example.shop.inventory.RedisStockService;

/** v2 新增：几个计数器，让你看到 Redis 替数据库挡掉了多少请求 */
@RestController
public class StatsController {
    private final ProductCacheService cache;
    private final RedisStockService stock;
    private final IdempotentRunner consumers;

    public StatsController(ProductCacheService cache, RedisStockService stock, IdempotentRunner consumers) {
        this.cache = cache;
        this.stock = stock;
        this.consumers = consumers;
    }

    @GetMapping("/stats")
    public Map<String, Object> stats() {
        return Map.of("dbDetailQueries", cache.dbQueries(), "ordersRejectedByRedis", stock.rejectedCount(),
                "consumers", consumers.stats());     // v3 新增：每个消费者处理了几条、跳过了几条重复的
    }
}
