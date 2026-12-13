package com.example.shop.inventory;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;

@Service
public class InventoryService {
    private final JdbcTemplate jdbc;

    public InventoryService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public int stockOf(long productId) {
        Integer s = jdbc.query("SELECT stock FROM inventory WHERE product_id = ?",
                rs -> rs.next() ? rs.getInt(1) : 0, productId);
        return s == null ? 0 : s;
    }

    /**
     * 扣库存。关键在 WHERE 里的 stock >= ?：
     * 「检查够不够」和「扣减」是同一条 UPDATE，数据库会给这一行加锁，按顺序执行，
     * 所以几十个人同时抢最后几件也不会扣成负数（不会超卖）。
     * 返回 true 表示扣成功，false 表示库存不够。
     */
    public boolean deduct(long productId, int quantity) {
        int rows = jdbc.update("UPDATE inventory SET stock = stock - ? WHERE product_id = ? AND stock >= ?",
                quantity, productId, quantity);
        return rows == 1;
    }
}
