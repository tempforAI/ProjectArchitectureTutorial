package com.example.rdbmsdemo;

import org.springframework.stereotype.Service;

import java.sql.Connection;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

/** 并发扣库存：200 个人同时抢 100 件，比较四种写法 */
@Service
public class StockService {

    /** 模拟「读到库存之后、写回之前」的业务处理时间（算优惠、校验等），让并发问题更容易出现 */
    private static final long THINK_MILLIS = 2;

    /** 一次购买的结果：是否买到、重试了几次 */
    record Outcome(String result, int retries) {
    }

    private final Databases dbs;

    public StockService(Databases dbs) {
        this.dbs = dbs;
    }

    private static void think() {
        try {
            Thread.sleep(THINK_MILLIS);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }

    /** 朴素写法：先查再改，改的时候直接写「我算出来的新值」。两个人同时读到 50，都写回 49，丢了一次扣减 */
    static Outcome buyNaive(Connection conn) throws SQLException {
        int stock = Jdbc.stockOf(conn);
        if (stock <= 0) {
            return new Outcome("sold_out", 0);
        }
        think();
        Jdbc.update(conn, "UPDATE product SET stock = ? WHERE id = 1", stock - 1);
        return new Outcome("sold", 0);
    }

    /** 悲观锁：SELECT ... FOR UPDATE 把这一行锁住，别人要等我提交才能读写它 */
    static Outcome buyPessimistic(Connection conn) throws SQLException {
        conn.setAutoCommit(false);
        try {
            int stock = (int) Jdbc.scalar(conn, "SELECT stock FROM product WHERE id = 1 FOR UPDATE");
            if (stock <= 0) {
                conn.commit();
                return new Outcome("sold_out", 0);
            }
            think();
            Jdbc.update(conn, "UPDATE product SET stock = stock - 1 WHERE id = 1");
            conn.commit();
            return new Outcome("sold", 0);
        } catch (SQLException e) {
            conn.rollback();
            throw e;
        } finally {
            conn.setAutoCommit(true);
        }
    }

    /** 乐观锁：不加锁，更新时带上「我读到的版本号」，版本号变了说明有人抢先改过，重试 */
    static Outcome buyOptimistic(Connection conn) throws SQLException {
        int retries = 0;
        while (retries < 200) {
            List<Object> row = Jdbc.query(conn, "SELECT stock, version FROM product WHERE id = 1").get(0);
            int stock = ((Number) row.get(0)).intValue();
            int version = ((Number) row.get(1)).intValue();
            if (stock <= 0) {
                return new Outcome("sold_out", retries);
            }
            think();
            int n = Jdbc.update(conn, "UPDATE product SET stock = stock - 1, version = version + 1 "
                    + "WHERE id = 1 AND version = ?", version);
            if (n == 1) {
                return new Outcome("sold", retries);
            }
            retries++;          // 0 行被更新：版本号已经变了，重新读一遍再试
        }
        return new Outcome("gave_up", retries);
    }

    /** 条件更新：一条 SQL 搞定，「库存大于 0」的判断和扣减在数据库里原子地完成 */
    static Outcome buyAtomic(Connection conn) throws SQLException {
        int n = Jdbc.update(conn, "UPDATE product SET stock = stock - 1 WHERE id = 1 AND stock > 0");
        return new Outcome(n == 1 ? "sold" : "sold_out", 0);
    }

    public Map<String, Object> run(String db, String mode, int buyers) throws Exception {
        try (Connection admin = dbs.get(db)) {
            Jdbc.resetStock(admin);
        }
        int workers = 20;
        ExecutorService pool = Executors.newFixedThreadPool(workers);
        List<Future<Outcome>> futures = new ArrayList<>();
        long t0 = System.nanoTime();
        for (int i = 0; i < buyers; i++) {
            futures.add(pool.submit(() -> {
                try (Connection conn = dbs.get(db)) {      // 每个购买者从连接池借一条连接
                    return switch (mode) {
                        case "naive" -> buyNaive(conn);
                        case "pessimistic" -> buyPessimistic(conn);
                        case "optimistic" -> buyOptimistic(conn);
                        case "atomic" -> buyAtomic(conn);
                        default -> throw new IllegalArgumentException("mode 只能是 naive/pessimistic/optimistic/atomic");
                    };
                }
            }));
        }
        int sold = 0;
        int soldOut = 0;
        int retries = 0;
        for (Future<Outcome> f : futures) {
            Outcome o = f.get();
            sold += o.result().equals("sold") ? 1 : 0;
            soldOut += o.result().equals("sold_out") ? 1 : 0;
            retries += o.retries();
        }
        long ms = Math.round((System.nanoTime() - t0) / 1e6);
        pool.shutdown();

        int finalStock;
        try (Connection admin = dbs.get(db)) {
            finalStock = Jdbc.stockOf(admin);
        }
        Map<String, Object> r = new LinkedHashMap<>();
        r.put("db", db);
        r.put("mode", mode);
        r.put("buyers", buyers);
        r.put("sold", sold);
        r.put("soldOut", soldOut);
        r.put("retries", retries);
        r.put("finalStock", finalStock);
        // 卖出件数 + 剩余库存 应该正好等于 100，否则就是超卖或者少扣
        r.put("correct", sold + finalStock == 100 && finalStock >= 0);
        r.put("ms", ms);
        return r;
    }
}
