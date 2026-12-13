package com.example.shop.inventory;

import org.springframework.boot.CommandLineRunner;
import org.springframework.core.annotation.Order;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;

/**
 * 启动预热：以数据库为准，把每个商品的库存写进 Redis。
 *
 * 演示用的简化做法：示例默认用内存数据库，每次重启数据都会重置，所以要让 Redis 跟着重置。
 * 生产环境多个实例时不能这样做：一个实例重启会覆盖其他实例正在扣的库存。
 * 真实做法是由单独的初始化任务在商品上架、活动开始前写入，并用定时对账任务核对。
 */
@Component
@Order(2)          // 在 DataInitializer（放示例数据）之后执行
public class StockWarmup implements CommandLineRunner {
    private final JdbcTemplate jdbc;
    private final RedisStockService stock;

    public StockWarmup(JdbcTemplate jdbc, RedisStockService stock) {
        this.jdbc = jdbc;
        this.stock = stock;
    }

    @Override
    public void run(String... args) {
        for (Long id : jdbc.queryForList("SELECT product_id FROM inventory", Long.class)) {
            stock.overwriteFromDb(id);
        }
    }
}
