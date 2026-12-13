package com.example.shop.adapter.out.jdbc;

import com.example.shop.application.port.out.ProductRepository;
import com.example.shop.domain.Product;
import org.springframework.jdbc.core.RowMapper;

import java.util.List;
import java.util.Optional;

/** 出站适配器：把「商品仓储」端口接到关系数据库上 */
public class JdbcProductRepository implements ProductRepository {
    private static final RowMapper<Product> MAPPER =
            (rs, i) -> new Product(rs.getLong("id"), rs.getString("name"), rs.getInt("price"));
    private final JdbcDatabase db;

    public JdbcProductRepository(JdbcDatabase db) {
        this.db = db;
    }

    @Override
    public Optional<Product> findById(long id) {
        return db.jdbc.query("SELECT id, name, price FROM product WHERE id = ?", MAPPER, id).stream().findFirst();
    }

    @Override
    public List<Product> findAll() {
        return db.jdbc.query("SELECT id, name, price FROM product ORDER BY id", MAPPER);
    }
}
