package com.example.shop.common;

import java.util.Map;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

import com.example.shop.catalog.ProductCacheService;
import com.example.shop.inventory.RedisStockService;

/** v2 新增：几个计数器，让你看到 Redis 替数据库挡掉了多少请求 */
@RestController
public class StatsController {
    private final ProductCacheService cache;
    private final RedisStockService stock;

    public StatsController(ProductCacheService cache, RedisStockService stock) {
        this.cache = cache;
        this.stock = stock;
    }

    @GetMapping("/stats")
    public Map<String, Object> stats() {
        return Map.of("dbDetailQueries", cache.dbQueries(), "ordersRejectedByRedis", stock.rejectedCount());
    }
}
