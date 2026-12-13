package com.example.shop.catalog;

import java.math.BigDecimal;
import java.util.List;
import java.util.Optional;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.core.RowMapper;
import org.springframework.stereotype.Repository;

/** 商品表的读写。v1 里这些 SQL 写在 ProductService 里，v2 抽出来，让缓存层和业务层都能用 */
@Repository
public class ProductRepository {
    private static final RowMapper<Product> MAPPER = (rs, i) -> new Product(
            rs.getLong("id"), rs.getString("name"), rs.getBigDecimal("price"), rs.getString("description"));

    private final JdbcTemplate jdbc;

    public ProductRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public List<Product> listAll() {
        return jdbc.query("SELECT id, name, price, description FROM product ORDER BY id", MAPPER);
    }

    public Optional<Product> find(long id) {
        return jdbc.query("SELECT id, name, price, description FROM product WHERE id = ?", MAPPER, id)
                .stream().findFirst();
    }

    public boolean update(long id, String name, BigDecimal price) {
        return jdbc.update("UPDATE product SET name = ?, price = ? WHERE id = ?", name, price, id) == 1;
    }
}
