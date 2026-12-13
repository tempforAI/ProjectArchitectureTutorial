package com.example.idlock;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;
import org.springframework.transaction.support.TransactionTemplate;

/**
 * 号段模式（美团 Leaf-segment 的思路）：一次从 leaf_alloc 表领 step 个号，用完再领；
 * 用掉 10% 就提前领下一段（双 buffer）。Leaf 用异步线程预加载，这里为了好懂同步领。
 */
@Component
public class SegmentIdGenerator {
    private static final String BIZ_TAG = "order";
    private static final long STEP = 10;

    private final JdbcTemplate jdbc;
    private final TransactionTemplate tx;
    private long[] current;          // {起, 止, 下一个}
    private long[] nextSegment;
    private int dbCalls;

    public SegmentIdGenerator(JdbcTemplate jdbc, TransactionTemplate tx) {
        this.jdbc = jdbc;
        this.tx = tx;
        reset();
    }

    public synchronized void reset() {
        jdbc.execute("DROP TABLE IF EXISTS leaf_alloc");
        jdbc.execute("CREATE TABLE leaf_alloc (biz_tag VARCHAR(64) PRIMARY KEY, max_id BIGINT NOT NULL, step INT NOT NULL)");
        jdbc.update("INSERT INTO leaf_alloc VALUES (?, 0, ?)", BIZ_TAG, STEP);
        current = null;
        nextSegment = null;
        dbCalls = 0;
    }

    private long[] loadSegment() {
        // UPDATE 和 SELECT 放在一个事务里：多台机器同时领，数据库的行锁保证每台领到不同的段
        long[] seg = tx.execute(status -> {
            jdbc.update("UPDATE leaf_alloc SET max_id = max_id + step WHERE biz_tag = ?", BIZ_TAG);
            return jdbc.queryForObject("SELECT max_id, step FROM leaf_alloc WHERE biz_tag = ?",
                    (rs, i) -> new long[]{rs.getLong(1) - rs.getLong(2) + 1, rs.getLong(1), rs.getLong(1) - rs.getLong(2) + 1},
                    BIZ_TAG);
        });
        dbCalls++;
        return seg;
    }

    public synchronized long nextId() {
        if (current == null) current = loadSegment();
        if (current[2] > current[1]) {                        // 当前段用完：切到预加载好的下一段
            current = nextSegment != null ? nextSegment : loadSegment();
            nextSegment = null;
        }
        long id = current[2]++;
        if (nextSegment == null && current[2] - current[0] >= STEP * 0.1) {
            nextSegment = loadSegment();
        }
        return id;
    }

    public synchronized int dbCalls() {
        return dbCalls;
    }
}
