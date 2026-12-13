package com.example.shop.adapter.out.jdbc;

import com.example.shop.application.port.out.Transactions;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.datasource.DataSourceTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

import javax.sql.DataSource;
import java.util.function.Supplier;

/**
 * 数据库版的「事务端口」实现，顺便负责建表和初始数据。
 * Spring 的 JdbcTemplate、TransactionTemplate 只出现在 adapter.out.jdbc 这个包里，业务核心看不见它们。
 */
public class JdbcDatabase implements Transactions {
    final JdbcTemplate jdbc;
    private final TransactionTemplate tx;

    public JdbcDatabase(DataSource dataSource) {
        this.jdbc = new JdbcTemplate(dataSource);
        this.tx = new TransactionTemplate(new DataSourceTransactionManager(dataSource));
        jdbc.execute("CREATE TABLE IF NOT EXISTS product (id BIGINT PRIMARY KEY, name VARCHAR(64), price INT)");
        jdbc.execute("CREATE TABLE IF NOT EXISTS stock (product_id BIGINT PRIMARY KEY, quantity INT)");
        jdbc.execute("CREATE TABLE IF NOT EXISTS orders (id BIGINT AUTO_INCREMENT PRIMARY KEY, user_id VARCHAR(64),"
                + " amount INT, discount INT, total INT, status VARCHAR(16))");
        jdbc.execute("CREATE TABLE IF NOT EXISTS order_line (order_id BIGINT, product_id BIGINT, name VARCHAR(64),"
                + " price INT, quantity INT)");
        Integer count = jdbc.queryForObject("SELECT COUNT(*) FROM product", Integer.class);
        if (count == null || count == 0) {   // 文件数据库：只有第一次启动时才放初始数据，重启后数据还在
            reset();
        }
    }

    /** 演示用：恢复初始数据 */
    public void reset() {
        inTransaction(() -> {
            jdbc.update("DELETE FROM order_line");
            jdbc.update("DELETE FROM orders");
            jdbc.execute("ALTER TABLE orders ALTER COLUMN id RESTART WITH 1");
            jdbc.update("DELETE FROM stock");
            jdbc.update("DELETE FROM product");
            jdbc.update("INSERT INTO product VALUES (1, '机械键盘', 299), (2, '无线鼠标', 99), (3, '显示器', 1299)");
            jdbc.update("INSERT INTO stock VALUES (1, 10), (2, 5), (3, 2)");
            return null;
        });
    }

    @Override
    public <T> T inTransaction(Supplier<T> work) {
        return tx.execute(status -> work.get());   // 抛出 RuntimeException 时自动回滚
    }
}
