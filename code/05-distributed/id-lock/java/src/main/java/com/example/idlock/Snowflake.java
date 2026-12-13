package com.example.idlock;

import java.util.LinkedHashMap;
import java.util.Map;

/** 雪花算法：64 位 = 1 位符号 + 41 位时间戳 + 10 位机器号 + 12 位序列号 */
public class Snowflake {
    static final long EPOCH = 1735689600000L;        // 自定义纪元：2025-01-01 00:00:00 UTC
    static final int WORKER_BITS = 10, SEQ_BITS = 12;
    static final long MAX_SEQ = (1L << SEQ_BITS) - 1;
    static final long MAX_BACKWARD_MS = 5;

    private final long workerId;
    private long lastTs = -1, seq = 0;

    public Snowflake(long workerId) {
        this.workerId = workerId % (1L << WORKER_BITS);
    }

    public long workerId() {
        return workerId;
    }

    public synchronized long nextId() {
        long ts = System.currentTimeMillis();
        if (ts < lastTs) {
            long back = lastTs - ts;
            if (back > MAX_BACKWARD_MS) {
                throw new IllegalStateException("时钟回拨 " + back + " 毫秒，拒绝发号");
            }
            try {
                Thread.sleep(back);                           // 回拨不多：等时钟追上来
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
            ts = System.currentTimeMillis();
        }
        if (ts == lastTs) {
            seq = (seq + 1) & MAX_SEQ;
            if (seq == 0) {                                   // 这一毫秒用完了，自旋到下一毫秒
                while (ts <= lastTs) ts = System.currentTimeMillis();
            }
        } else {
            seq = 0;
        }
        lastTs = ts;
        return ((ts - EPOCH) << (WORKER_BITS + SEQ_BITS)) | (workerId << SEQ_BITS) | seq;
    }

    public static Map<String, Object> decode(long id) {
        var m = new LinkedHashMap<String, Object>();
        m.put("id", id);
        m.put("timestamp", (id >> (WORKER_BITS + SEQ_BITS)) + EPOCH);
        m.put("workerId", (id >> SEQ_BITS) & ((1L << WORKER_BITS) - 1));
        m.put("sequence", id & MAX_SEQ);
        return m;
    }
}
