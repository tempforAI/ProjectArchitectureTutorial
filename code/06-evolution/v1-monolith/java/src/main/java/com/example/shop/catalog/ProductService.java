package com.example.shop.catalog;

import java.util.List;
import java.util.Map;
import java.util.Optional;

import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.core.RowMapper;
import org.springframework.stereotype.Service;

import com.example.shop.common.ApiException;
import com.example.shop.common.DbLoadSimulator;
import com.example.shop.inventory.InventoryService;

@Service
public class ProductService {
    private static final RowMapper<Product> MAPPER = (rs, i) -> new Product(
            rs.getLong("id"), rs.getString("name"), rs.getBigDecimal("price"), rs.getString("description"));

    private final JdbcTemplate jdbc;
    private final DbLoadSimulator dbLoad;
    private final InventoryService inventory;

    public ProductService(JdbcTemplate jdbc, DbLoadSimulator dbLoad, InventoryService inventory) {
        this.jdbc = jdbc;
        this.dbLoad = dbLoad;
        this.inventory = inventory;
    }

    public List<Product> listAll() {
        return jdbc.query("SELECT id, name, price, description FROM product ORDER BY id", MAPPER);
    }

    /** 轻量查询：只查商品表，给下单时核对价格用 */
    public Optional<Product> find(long id) {
        return jdbc.query("SELECT id, name, price, description FROM product WHERE id = ?", MAPPER, id)
                .stream().findFirst();
    }

    /**
     * 商品详情页：商品信息 + 库存。真实项目里还会查图片、评价汇总等，是个「重查询」，
     * 用 DbLoadSimulator 模拟它的耗时和数据库的承载上限。
     * v1 每次都老老实实查数据库；v2 会在这里加 Redis 缓存。
     */
    public Map<String, Object> detail(long id) {
        dbLoad.heavyQuery();
        Product p = find(id).orElseThrow(() -> new ApiException(HttpStatus.NOT_FOUND, "商品不存在"));
        return Map.of("id", p.id(), "name", p.name(), "price", p.price(), "description", p.description(),
                "stock", inventory.stockOf(id));
    }
}
