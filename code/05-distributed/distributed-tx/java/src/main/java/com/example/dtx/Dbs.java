package com.example.dtx;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.datasource.DataSourceTransactionManager;
import org.springframework.jdbc.datasource.DriverManagerDataSource;
import org.springframework.stereotype.Component;
import org.springframework.transaction.support.TransactionTemplate;

import java.util.List;

/**
 * 四个「服务」各自的数据库。
 *
 * 真实系统里它们是四个独立部署的服务、四个独立的 MySQL；为了一条命令就能跑起来，
 * 这里放在同一个进程里，但每个服务一个独立的 H2 内存数据库：
 * 一个库上的事务管不到另一个库，和「跨库没法用一个本地事务」是一模一样的处境。
 */
@Component
public class Dbs {
    public static final int INITIAL_STOCK = 10;      // 商品 100 的初始库存
    public static final int INITIAL_BALANCE = 1000;  // 用户 1 的初始余额（元）

    /** 一个库：JdbcTemplate 执行 SQL，TransactionTemplate 把几条 SQL 包进一个本地事务 */
    public record Db(JdbcTemplate jdbc, TransactionTemplate tx) {}

    public final Db order = create("order_db");       // 订单服务：订单、本地消息表、Saga 日志
    public final Db inventory = create("inventory_db"); // 库存服务
    public final Db account = create("account_db");   // 账户服务
    public final Db points = create("points_db");     // 积分服务：积分、消费记录

    private static Db create(String name) {
        var ds = new DriverManagerDataSource("jdbc:h2:mem:" + name + ";MODE=MySQL;DB_CLOSE_DELAY=-1");
        return new Db(new JdbcTemplate(ds), new TransactionTemplate(new DataSourceTransactionManager(ds)));
    }

    public Dbs() {
        initAll();
    }

    public synchronized void initAll() {
        exec(order, List.of(
                "DROP TABLE IF EXISTS orders", "DROP TABLE IF EXISTS outbox", "DROP TABLE IF EXISTS saga_log",
                """
                CREATE TABLE orders (
                    id       BIGINT AUTO_INCREMENT PRIMARY KEY,
                    user_id  BIGINT NOT NULL,
                    amount   INT NOT NULL,
                    status   VARCHAR(16) NOT NULL,      -- CREATED / PENDING / CONFIRMED / CANCELLED
                    kind     VARCHAR(16) NOT NULL,      -- naive / outbox / saga
                    saga_id  VARCHAR(64) UNIQUE         -- 一个 Saga 只建一个订单
                )""",
                """
                CREATE TABLE outbox (
                    id        BIGINT AUTO_INCREMENT PRIMARY KEY,   -- 投递时按 id 顺序发
                    event_id  VARCHAR(64) NOT NULL UNIQUE,         -- 消息唯一 id，下游拿它去重
                    topic     VARCHAR(64) NOT NULL,
                    payload   VARCHAR(1000) NOT NULL,
                    status    VARCHAR(8) NOT NULL DEFAULT 'NEW',   -- NEW 待投递 / SENT 已投递
                    retries   INT NOT NULL DEFAULT 0
                )""",
                """
                CREATE TABLE saga_log (
                    id       BIGINT AUTO_INCREMENT PRIMARY KEY,
                    saga_id  VARCHAR(64) NOT NULL,
                    step     VARCHAR(32) NOT NULL,
                    action   VARCHAR(16) NOT NULL,      -- EXECUTE / COMPENSATE
                    result   VARCHAR(16) NOT NULL,      -- OK / FAILED
                    detail   VARCHAR(200)
                )"""));
        exec(inventory, List.of(
                "DROP TABLE IF EXISTS stock", "DROP TABLE IF EXISTS stock_log",
                "CREATE TABLE stock (product_id BIGINT PRIMARY KEY, available INT NOT NULL)",
                // 库存流水：(saga_id, type) 唯一，扣减和回补都靠它做幂等（5.3 的「流水表 + 唯一索引」）
                """
                CREATE TABLE stock_log (
                    saga_id VARCHAR(64) NOT NULL, type VARCHAR(8) NOT NULL,
                    product_id BIGINT NOT NULL, quantity INT NOT NULL,
                    PRIMARY KEY (saga_id, type)
                )""",
                "INSERT INTO stock VALUES (100, " + INITIAL_STOCK + ")"));
        exec(account, List.of(
                "DROP TABLE IF EXISTS account", "DROP TABLE IF EXISTS account_log",
                "CREATE TABLE account (user_id BIGINT PRIMARY KEY, balance INT NOT NULL)",
                """
                CREATE TABLE account_log (
                    saga_id VARCHAR(64) NOT NULL, type VARCHAR(8) NOT NULL,
                    user_id BIGINT NOT NULL, amount INT NOT NULL,
                    PRIMARY KEY (saga_id, type)
                )""",
                "INSERT INTO account VALUES (1, " + INITIAL_BALANCE + ")"));
        exec(points, List.of(
                "DROP TABLE IF EXISTS user_points", "DROP TABLE IF EXISTS consumed_message",
                "CREATE TABLE user_points (user_id BIGINT PRIMARY KEY, points INT NOT NULL)",
                "CREATE TABLE consumed_message (message_id VARCHAR(64) PRIMARY KEY)"));
    }

    private static void exec(Db db, List<String> sqls) {
        sqls.forEach(db.jdbc()::execute);
    }

    /** 查一个数，查不到返回 null */
    public static Integer one(Db db, String sql, Object... args) {
        List<Integer> r = db.jdbc().queryForList(sql, Integer.class, args);
        return r.isEmpty() ? null : r.get(0);
    }
}
