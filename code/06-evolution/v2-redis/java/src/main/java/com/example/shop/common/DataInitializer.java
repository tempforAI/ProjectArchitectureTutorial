package com.example.shop.common;

import java.math.BigDecimal;

import org.springframework.boot.CommandLineRunner;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;

/** 启动时如果商品表是空的，放进 5 件示例商品和它们的库存 */
@Component
@org.springframework.core.annotation.Order(1)
public class DataInitializer implements CommandLineRunner {
    private final JdbcTemplate jdbc;

    public DataInitializer(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Override
    public void run(String... args) {
        Integer count = jdbc.queryForObject("SELECT COUNT(*) FROM product", Integer.class);
        if (count != null && count > 0) {
            return;
        }
        Object[][] seeds = {
                {1L, "机械键盘", "299.00", "87 键，茶轴", 100},
                {2L, "降噪耳机", "899.00", "主动降噪，续航 30 小时", 50},
                {3L, "保温杯", "59.00", "500ml，保温 12 小时", 200},
                {4L, "双肩包", "199.00", "15 寸电脑仓", 80},
                {5L, "限量球鞋", "1299.00", "限量发售，每人限购一双", 10},
        };
        for (Object[] s : seeds) {
            jdbc.update("INSERT INTO product (id, name, price, description) VALUES (?, ?, ?, ?)",
                    s[0], s[1], new BigDecimal((String) s[2]), s[3]);
            jdbc.update("INSERT INTO inventory (product_id, stock) VALUES (?, ?)", s[0], s[4]);
        }
    }
}
