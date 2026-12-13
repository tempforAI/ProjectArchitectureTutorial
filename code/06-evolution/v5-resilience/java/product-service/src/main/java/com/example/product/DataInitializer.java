package com.example.product;

import java.math.BigDecimal;

import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;

/** 商品表为空时放进 6 件示例商品（前 5 件和 v1 到 v4 一样） */
@Component
public class DataInitializer implements ApplicationRunner {
    private final JdbcTemplate jdbc;

    public DataInitializer(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Override
    public void run(ApplicationArguments args) {
        Integer n = jdbc.queryForObject("SELECT COUNT(*) FROM product", Integer.class);
        if (n != null && n > 0) {
            return;
        }
        Object[][] seeds = {
                {1, "机械键盘", "299.00", "87 键，茶轴"},
                {2, "降噪耳机", "899.00", "主动降噪，续航 30 小时"},
                {3, "保温杯", "59.00", "500ml，保温 12 小时"},
                {4, "双肩包", "199.00", "15 寸电脑仓"},
                {5, "限量球鞋", "1299.00", "限量发售，每人限购一双"},
                {6, "限量手办", "499.00", "v5 新增的秒杀商品，每人限购一个"},
        };
        for (Object[] s : seeds) {
            jdbc.update("INSERT INTO product (id, name, price, description) VALUES (?, ?, ?, ?)",
                    s[0], s[1], new BigDecimal((String) s[2]), s[3]);
        }
    }
}
