package com.example.rdbmsdemo;

import org.springframework.stereotype.Service;

import java.sql.Connection;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/** 建表造数据、索引与执行计划、隔离级别、JSON 查询这四个实验 */
@Service
public class DemoService {

    private final Databases dbs;

    public DemoService(Databases dbs) {
        this.dbs = dbs;
    }

    // ------------------------------------------------------------------
    // 1. 建表、造数据
    // ------------------------------------------------------------------
    public Map<String, Object> setup(String db) throws SQLException {
        long t0 = System.nanoTime();
        try (Connection conn = dbs.get(db)) {
            for (String s : db.equals("mysql") ? Sql.MYSQL_SETUP : Sql.PG_SETUP) {
                Jdbc.update(conn, s);
            }
            Map<String, Object> r = new LinkedHashMap<>();
            r.put("db", db);
            r.put("orders", Jdbc.scalar(conn, "SELECT COUNT(*) FROM orders"));
            r.put("productDocs", Jdbc.scalar(conn, "SELECT COUNT(*) FROM product_doc"));
            r.put("seconds", Math.round((System.nanoTime() - t0) / 1e8) / 10.0);
            return r;
        }
    }

    // ------------------------------------------------------------------
    // 2. 索引与执行计划
    // ------------------------------------------------------------------

    /** 把执行计划里的 cost 数字去掉，只留下「怎么查」的关键信息，方便阅读 */
    static List<String> cleanPlan(List<List<Object>> rows) {
        List<String> lines = new ArrayList<>();
        for (List<Object> row : rows) {
            String text = String.valueOf(row.get(0))
                    .replaceAll("\\s*\\(cost=[^)]*\\)", "")
                    .replaceAll("\\s*\\(actual[^)]*\\)", "");
            for (String ln : text.split("\n")) {
                if (!ln.isBlank()) {
                    lines.add(ln.stripTrailing());
                }
            }
        }
        return lines;
    }

    /** 同一条查询跑 times 次，取平均毫秒数 */
    static double timed(Connection conn, String sql, Object... params) throws SQLException {
        int times = 20;
        long t0 = System.nanoTime();
        for (int i = 0; i < times; i++) {
            Jdbc.query(conn, sql, params);
        }
        return Math.round((System.nanoTime() - t0) / 1e4 / times) / 100.0;
    }

    private static Map<String, Object> planAndTime(Connection conn, String db, String sql, Object... params)
            throws SQLException {
        Map<String, Object> r = new LinkedHashMap<>();
        r.put("plan", cleanPlan(Jdbc.query(conn, Sql.EXPLAIN.get(db) + sql, params)));
        r.put("avgMs", timed(conn, sql, params));
        return r;
    }

    public Map<String, Object> indexDemo(String db) throws SQLException {
        Object[] params = {42, "PAID"};
        try (Connection conn = dbs.get(db)) {
            try {
                Jdbc.update(conn, Sql.DROP_INDEX.get(db));   // 先确保没有索引
            } catch (SQLException ignored) {
                // 索引本来就不存在
            }
            Map<String, Object> before = planAndTime(conn, db, Sql.ORDER_QUERY, params);
            Jdbc.update(conn, Sql.CREATE_INDEX);              // 建联合索引 (user_id, status, created_at)
            Jdbc.update(conn, Sql.ANALYZE.get(db));           // 更新统计信息，让优化器知道新索引
            Map<String, Object> after = planAndTime(conn, db, Sql.ORDER_QUERY, params);

            Map<String, Object> r = new LinkedHashMap<>();
            r.put("db", db);
            r.put("query", Sql.ORDER_QUERY.replaceFirst("\\?", "42").replaceFirst("\\?", "'PAID'"));
            r.put("rows", Jdbc.query(conn, Sql.ORDER_QUERY, params).size());
            r.put("before", before);
            r.put("after", after);
            double b = (double) before.get("avgMs");
            double a = (double) after.get("avgMs");
            r.put("speedup", Math.round(b / Math.max(a, 0.01) * 10) / 10.0);
            return r;
        }
    }

    // ------------------------------------------------------------------
    // 3. 事务隔离级别
    // ------------------------------------------------------------------

    /** 事务 A 在读库存的过程中，事务 B 改了库存并提交。看 A 前后两次读到的值，以及 A 再去改库存会怎样 */
    public Map<String, Object> isolation(String db, String level) throws SQLException {
        int jdbcLevel = switch (level) {
            case "READ COMMITTED" -> Connection.TRANSACTION_READ_COMMITTED;
            case "REPEATABLE READ" -> Connection.TRANSACTION_REPEATABLE_READ;
            default -> throw new IllegalArgumentException("level 只能是 READ COMMITTED 或 REPEATABLE READ");
        };
        List<String> steps = new ArrayList<>();
        try (Connection a = dbs.get(db); Connection b = dbs.get(db)) {
            Jdbc.resetStock(b);
            a.setTransactionIsolation(jdbcLevel);
            a.setAutoCommit(false);                        // 开启事务
            try {
                steps.add("A 开启事务（" + level + "），第一次读库存：" + Jdbc.stockOf(a));

                Jdbc.update(b, "UPDATE product SET stock = stock - 10 WHERE id = 1");   // B 自动提交
                steps.add("B 把库存减 10 并提交");

                steps.add("A 第二次读库存：" + Jdbc.stockOf(a));
                try {
                    Jdbc.update(a, "UPDATE product SET stock = stock - 1 WHERE id = 1");
                    steps.add("A 执行 UPDATE stock = stock - 1：成功，A 再读库存：" + Jdbc.stockOf(a));
                    a.commit();
                    steps.add("A 提交");
                } catch (SQLException e) {
                    steps.add("A 执行 UPDATE stock = stock - 1：失败，" + e.getMessage().lines().findFirst().orElse(""));
                    a.rollback();
                    steps.add("A 回滚（业务代码应该捕获这个错误并重试整个事务）");
                }
            } finally {
                // 连接要还回连接池，把它恢复成默认状态
                a.setAutoCommit(true);
                a.setTransactionIsolation(db.equals("mysql")
                        ? Connection.TRANSACTION_REPEATABLE_READ : Connection.TRANSACTION_READ_COMMITTED);
            }
            steps.add("最终库存：" + Jdbc.stockOf(b));
        }
        Map<String, Object> r = new LinkedHashMap<>();
        r.put("db", db);
        r.put("level", level);
        r.put("steps", steps);
        return r;
    }

    // ------------------------------------------------------------------
    // 5. JSON 查询
    // ------------------------------------------------------------------
    public Map<String, Object> jsonDemo(String db) throws SQLException {
        String q = Sql.JSON_QUERY.get(db);
        try (Connection conn = dbs.get(db)) {
            for (String s : Sql.JSON_DROP.get(db)) {
                try {
                    Jdbc.update(conn, s);
                } catch (SQLException ignored) {
                    // 索引本来就不存在
                }
            }
            Map<String, Object> before = planAndTime(conn, db, q);
            for (String s : Sql.JSON_INDEX.get(db)) {
                Jdbc.update(conn, s);
            }
            Jdbc.update(conn, db.equals("mysql") ? "ANALYZE TABLE product_doc" : "ANALYZE product_doc");
            Map<String, Object> after = planAndTime(conn, db, q);

            Map<String, Object> r = new LinkedHashMap<>();
            r.put("db", db);
            r.put("query", q);
            r.put("count", Jdbc.scalar(conn, q));
            r.put("indexes", Sql.JSON_INDEX.get(db));
            r.put("before", before);
            r.put("after", after);
            return r;
        }
    }

}
