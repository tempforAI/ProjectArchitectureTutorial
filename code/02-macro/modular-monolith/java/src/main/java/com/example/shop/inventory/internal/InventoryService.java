package com.example.shop.inventory.internal;

import com.example.shop.admin.ResetRequested;
import com.example.shop.inventory.InsufficientStockException;
import com.example.shop.inventory.InventoryApi;
import org.springframework.context.event.EventListener;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

import java.util.LinkedHashMap;
import java.util.Map;

/** 只有它能读写 inventory_stock 表。订单模块不知道这张表的存在 */
@Service
class InventoryService implements InventoryApi {
    private final JdbcTemplate jdbc;

    InventoryService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Override
    @Transactional(propagation = Propagation.MANDATORY)   // 必须加入调用方（下单）的事务：同一个数据库，事务照样能用
    public void reserve(long productId, int quantity) {
        // 带条件的更新：库存够才扣，一条 SQL 完成「判断 + 扣减」，并发下也不会超卖
        int rows = jdbc.update("UPDATE inventory_stock SET quantity = quantity - ? WHERE product_id = ? AND quantity >= ?",
                quantity, productId, quantity);
        if (rows == 0) {
            Integer left = jdbc.query("SELECT quantity FROM inventory_stock WHERE product_id = ?",
                    (rs, i) -> rs.getInt(1), productId).stream().findFirst().orElse(0);
            throw new InsufficientStockException(productId, left);
        }
    }

    @Override
    public Map<Long, Integer> stockLevels() {
        Map<Long, Integer> m = new LinkedHashMap<>();
        jdbc.query("SELECT product_id, quantity FROM inventory_stock ORDER BY product_id",
                rs -> { m.put(rs.getLong(1), rs.getInt(2)); });
        return m;
    }

    @EventListener
    void on(ResetRequested e) {
        jdbc.update("DELETE FROM inventory_stock");
        jdbc.update("INSERT INTO inventory_stock VALUES (1, 10), (2, 5), (3, 2)");
    }
}
