package com.example.esdemo;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Map;
import java.util.Optional;

/** 主库（SQLite，相当于 MySQL）的读写 */
@Repository
public class ProductRepository {

    private final JdbcTemplate jdbc;

    public ProductRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    /** 建表并写入商品 */
    public void recreate(Map<Long, Product> products) {
        jdbc.execute("DROP TABLE IF EXISTS product");
        jdbc.execute("DROP TABLE IF EXISTS outbox");
        jdbc.execute("CREATE TABLE product (id INTEGER PRIMARY KEY, title TEXT, brand TEXT, category TEXT, "
                + "price REAL, sales INTEGER, tags TEXT)");
        // 发件箱表：和业务数据在同一个事务里写入，记录「哪个商品需要同步到 ES」
        jdbc.execute("CREATE TABLE outbox (id INTEGER PRIMARY KEY AUTOINCREMENT, product_id INTEGER NOT NULL)");
        List<Object[]> rows = new ArrayList<>();
        products.forEach((id, p) -> rows.add(new Object[]{id, p.title(), p.brand(), p.category(), p.price(),
                p.sales(), String.join(",", p.tags())}));
        jdbc.batchUpdate("INSERT INTO product VALUES (?, ?, ?, ?, ?, ?, ?)", rows);
    }

    public Optional<Product> find(long id) {
        List<Product> list = jdbc.query("SELECT * FROM product WHERE id = ?", (rs, i) -> new Product(
                rs.getString("title"), rs.getString("brand"), rs.getString("category"), rs.getDouble("price"),
                rs.getInt("sales"), Arrays.asList(rs.getString("tags").split(","))), id);
        return list.stream().findFirst();
    }

    public List<Long> allIds() {
        return jdbc.queryForList("SELECT id FROM product", Long.class);
    }

    public int updatePrice(long id, double price) {
        return jdbc.update("UPDATE product SET price = ? WHERE id = ?", price, id);
    }

    public void addOutbox(long productId) {
        jdbc.update("INSERT INTO outbox (product_id) VALUES (?)", productId);
    }

    /** 发件箱里最早的一批记录：每行是 [发件箱 id, 商品 id] */
    public List<long[]> outboxBatch(int limit) {
        return jdbc.query("SELECT id, product_id FROM outbox ORDER BY id LIMIT ?",
                (rs, i) -> new long[]{rs.getLong(1), rs.getLong(2)}, limit);
    }

    public void deleteOutboxUpTo(long id) {
        jdbc.update("DELETE FROM outbox WHERE id <= ?", id);
    }

    public long outboxPending() {
        return jdbc.queryForObject("SELECT COUNT(*) FROM outbox", Long.class);
    }

    /** LIKE '%关键词%'：必须原样连续出现，没有相关度排序，前面有 % 也用不上索引 */
    public List<String> likeTop(String q, int limit) {
        return jdbc.queryForList("SELECT title FROM product WHERE title LIKE ? LIMIT ?", String.class,
                "%" + q + "%", limit);
    }

    public long likeCount(String q) {
        return jdbc.queryForObject("SELECT COUNT(*) FROM product WHERE title LIKE ?", Long.class, "%" + q + "%");
    }
}
