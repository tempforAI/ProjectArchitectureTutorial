package com.example.layers.infrastructure;

import com.example.layers.domain.Product;
import com.example.layers.domain.ProductRepository;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Repository;

import java.util.Optional;

@Repository
public class JdbcProductRepository implements ProductRepository {
    private final JdbcClient jdbc;

    public JdbcProductRepository(JdbcClient jdbc) {
        this.jdbc = jdbc;
    }

    @Override
    public Optional<Product> findBySku(String sku) {
        return jdbc.sql("SELECT sku, name, price_cents FROM product WHERE sku = ?")
                .param(sku)
                .query((rs, n) -> new Product(rs.getString("sku"), rs.getString("name"), rs.getLong("price_cents")))
                .optional();
    }

    @Override
    public boolean deductStock(String sku, int quantity) {
        // 条件更新：先查再改会有并发超卖，一条 UPDATE 带 stock >= ? 才是原子的
        int updated = jdbc.sql("UPDATE product SET stock = stock - ? WHERE sku = ? AND stock >= ?")
                .param(quantity).param(sku).param(quantity)
                .update();
        return updated == 1;
    }
}
