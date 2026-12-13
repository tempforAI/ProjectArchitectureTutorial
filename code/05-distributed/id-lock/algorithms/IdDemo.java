import java.util.ArrayList;
import java.util.List;

/**
 * 分布式 ID 算法对比（单文件，不需要任何中间件）：雪花算法、时钟回拨、workerId 冲突、号段模式（双 buffer）。
 *
 * 为了每次输出都一样，这里用「模拟时钟」代替真实时间，单位毫秒。
 * 运行（JDK 11+ 可以直接跑源文件）：java IdDemo.java
 */
public class IdDemo {
    static final long EPOCH = 1735689600000L;      // 自定义纪元：2025-01-01 00:00:00 UTC，41 位时间戳能用约 69 年
    static final int WORKER_BITS = 10, SEQ_BITS = 12;
    static final long MAX_SEQ = (1L << SEQ_BITS) - 1;   // 4095：同一毫秒最多 4096 个
    static final long MAX_BACKWARD_MS = 5;               // 回拨 5 毫秒以内：等一等；超过：拒绝发号

    /** 模拟时钟：可以前进，也可以被 NTP「拨回去」 */
    static class Clock {
        long now;
        Clock(long now) { this.now = now; }
        long millis() { return now; }
        void sleep(long ms) { now += ms; }
    }

    /** 64 位 = 1 位符号 + 41 位时间戳 + 10 位机器号 + 12 位序列号 */
    static class Snowflake {
        final long workerId;
        final Clock clock;
        long lastTs = -1, seq = 0;
        final List<String> log = new ArrayList<>();

        Snowflake(long workerId, Clock clock) {
            if (workerId < 0 || workerId >= (1L << WORKER_BITS)) throw new IllegalArgumentException("workerId 越界");
            this.workerId = workerId;
            this.clock = clock;
        }

        synchronized long nextId() {
            long ts = clock.millis();
            if (ts < lastTs) {                                    // 时钟回拨了
                long back = lastTs - ts;
                if (back > MAX_BACKWARD_MS) {
                    throw new IllegalStateException("时钟回拨 " + back + " 毫秒，超过 " + MAX_BACKWARD_MS + " 毫秒，拒绝发号");
                }
                log.add("时钟回拨 " + back + " 毫秒，不超过 " + MAX_BACKWARD_MS + " 毫秒：等 " + back + " 毫秒再发");
                clock.sleep(back);                                // 等时钟追上来
                ts = clock.millis();
            }
            if (ts == lastTs) {
                seq = (seq + 1) & MAX_SEQ;
                if (seq == 0) {                                   // 这一毫秒的 4096 个用完了，等下一毫秒
                    while (ts <= lastTs) {
                        clock.sleep(1);
                        ts = clock.millis();
                    }
                }
            } else {
                seq = 0;
            }
            lastTs = ts;
            return ((ts - EPOCH) << (WORKER_BITS + SEQ_BITS)) | (workerId << SEQ_BITS) | seq;
        }
    }

    static String decode(long id) {
        long ts = (id >> (WORKER_BITS + SEQ_BITS)) + EPOCH;
        long worker = (id >> SEQ_BITS) & ((1L << WORKER_BITS) - 1);
        long seq = id & MAX_SEQ;
        return "时间戳 " + ts + "，机器 " + worker + "，序列 " + seq;
    }

    /** 号段模式（美团 Leaf-segment 的思路）：一次从数据库领一段号，用完再领；用掉 10% 时提前把下一段领好（双 buffer） */
    static class SegmentIdGenerator {
        final long step;
        long dbMaxId = 0;            // 模拟数据库里 leaf_alloc 表的 max_id
        int dbCalls = 0;
        long[] current = null;       // {起, 止, 下一个}
        long[] nextSegment = null;
        final List<String> log = new ArrayList<>();

        SegmentIdGenerator(long step) { this.step = step; }

        long[] loadSegment() {
            // 真实场景：UPDATE leaf_alloc SET max_id = max_id + step WHERE biz_tag = 'order'; SELECT max_id ...
            // 这两句在一个事务里，多台机器同时领也不会领到同一段
            dbCalls++;
            dbMaxId += step;
            long start = dbMaxId - step + 1, end = dbMaxId;
            log.add("[数据库] 第 " + dbCalls + " 次：max_id = max_id + " + step + "，领到号段 [" + start + ", " + end + "]");
            return new long[]{start, end, start};
        }

        synchronized long nextId() {
            if (current == null) current = loadSegment();
            if (current[2] > current[1]) {                             // 当前号段用完了：切到预加载好的那段
                current = nextSegment != null ? nextSegment : loadSegment();
                nextSegment = null;
                log.add("切换到号段 [" + current[0] + ", " + current[1] + "]，不用等数据库");
            }
            long id = current[2]++;
            long used = current[2] - current[0];
            if (nextSegment == null && used >= step * 0.1) {           // 用掉 10%：提前领下一段（真实场景是异步线程）
                nextSegment = loadSegment();
            }
            return id;
        }

        void restart() {
            long dropped = current[1] - current[2] + 1;
            if (nextSegment != null) dropped += nextSegment[1] - nextSegment[0] + 1;
            log.add("服务重启：内存里没用完的 " + dropped + " 个号作废");
            current = null;
            nextSegment = null;
        }
    }

    static void title(String t) {
        String line = "=".repeat(64);
        System.out.println("\n" + line + "\n" + t + "\n" + line);
    }

    public static void main(String[] args) {
        title("1) 雪花算法：同一毫秒连发 3 个，下一毫秒再发 2 个");
        Clock clock = new Clock(EPOCH + 86_400_000L);              // 纪元后第一天
        Snowflake sf = new Snowflake(3, clock);
        List<Long> ids = new ArrayList<>();
        for (int i = 0; i < 5; i++) {
            if (i == 3) clock.sleep(1);
            ids.add(sf.nextId());
            System.out.println("   " + ids.get(i) + "  →  " + decode(ids.get(i)));
        }
        boolean increasing = true;
        for (int i = 1; i < ids.size(); i++) increasing &= ids.get(i - 1) < ids.get(i);
        System.out.println("   趋势递增：" + (increasing ? "True" : "False"));

        title("2) 时钟回拨：NTP 把时间往回拨");
        clock.now -= 3;
        System.out.println("   回拨 3 毫秒后发号：" + sf.nextId());
        for (String line : sf.log) System.out.println("   " + line);
        clock.now -= 200;
        try {
            sf.nextId();
        } catch (IllegalStateException e) {
            System.out.println("   回拨 200 毫秒后发号：失败，" + e.getMessage());
        }

        title("3) 两台机器配了同一个 workerId：同一毫秒发出的 ID 一模一样");
        Clock shared = new Clock(EPOCH + 86_400_000L + 500);
        Snowflake a = new Snowflake(7, shared), b = new Snowflake(7, shared);
        long ida = a.nextId(), idb = b.nextId();
        System.out.println("   机器 A：" + ida + "\n   机器 B：" + idb + "\n   重复：" + (ida == idb ? "True" : "False"));

        title("4) 号段模式：每次领 10 个，用掉 10% 就预加载下一段");
        SegmentIdGenerator gen = new SegmentIdGenerator(10);
        List<Long> got = new ArrayList<>();
        for (int i = 0; i < 25; i++) got.add(gen.nextId());
        for (String line : gen.log) System.out.println("   " + line);
        System.out.println("   发出的 ID：" + got.get(0) + " 到 " + got.get(got.size() - 1) + "，共 " + got.size()
                + " 个，访问数据库 " + gen.dbCalls + " 次");
        gen.log.clear();
        gen.restart();
        long after = gen.nextId();
        for (String line : gen.log) System.out.println("   " + line);
        System.out.println("   重启后第一个 ID：" + after + "（不连续，但绝不重复）");
    }
}
