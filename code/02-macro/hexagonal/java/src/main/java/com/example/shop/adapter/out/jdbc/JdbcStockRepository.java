package com.example.shop.adapter.out.jdbc;

import com.example.shop.application.port.out.StockRepository;

/** 出站适配器：库存表 */
public class JdbcStockRepository implements StockRepository {
    private final JdbcDatabase db;

    public JdbcStockRepository(JdbcDatabase db) {
        this.db = db;
    }

    @Override
    public int quantityOf(long productId) {
        // FOR UPDATE：在事务里锁住这一行，直到提交，别的下单请求只能等，避免两个人同时扣同一份库存
        return db.jdbc.query("SELECT quantity FROM stock WHERE product_id = ? FOR UPDATE",
                (rs, i) -> rs.getInt(1), productId).stream().findFirst().orElse(0);
    }

    @Override
    public void save(long productId, int quantity) {
        db.jdbc.update("UPDATE stock SET quantity = ? WHERE product_id = ?", quantity, productId);
    }
}
