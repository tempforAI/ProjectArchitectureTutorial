package com.example.inventory;

import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;

/** 库存表为空时放进示例库存。商品编号和商品服务里的 6 件示例商品对应（6 号是 v5 新增的秒杀商品） */
@Component
public class DataInitializer implements ApplicationRunner {
    private final JdbcTemplate jdbc;

    public DataInitializer(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Override
    public void run(ApplicationArguments args) {
        Integer n = jdbc.queryForObject("SELECT COUNT(*) FROM inventory", Integer.class);
        if (n != null && n > 0) {
            return;
        }
        int[][] seeds = {{1, 100}, {2, 50}, {3, 200}, {4, 80}, {5, 10}, {6, 50}};
        for (int[] s : seeds) {
            jdbc.update("INSERT INTO inventory (product_id, stock) VALUES (?, ?)", s[0], s[1]);
        }
    }
}
