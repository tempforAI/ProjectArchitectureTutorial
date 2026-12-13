package com.example.shop.catalog.internal;

import com.example.shop.admin.ResetRequested;
import com.example.shop.catalog.CatalogApi;
import com.example.shop.catalog.ProductView;
import org.springframework.context.event.EventListener;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;

import java.util.List;
import java.util.Optional;

/** CatalogApi 的实现。只有它能读写 catalog_product 表 */
@Service
class CatalogService implements CatalogApi {
    private final JdbcTemplate jdbc;

    CatalogService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Override
    public Optional<ProductView> findProduct(long id) {
        return jdbc.query("SELECT id, name, price FROM catalog_product WHERE id = ?",
                (rs, i) -> new ProductView(rs.getLong(1), rs.getString(2), rs.getInt(3)), id).stream().findFirst();
    }

    @Override
    public List<ProductView> listProducts() {
        return jdbc.query("SELECT id, name, price FROM catalog_product ORDER BY id",
                (rs, i) -> new ProductView(rs.getLong(1), rs.getString(2), rs.getInt(3)));
    }

    @EventListener
    void on(ResetRequested e) {
        jdbc.update("DELETE FROM catalog_product");
        jdbc.update("INSERT INTO catalog_product VALUES (1, '机械键盘', 299), (2, '无线鼠标', 99), (3, '显示器', 1299)");
    }
}
