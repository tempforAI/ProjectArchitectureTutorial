import java.io.FileDescriptor;
import java.io.FileOutputStream;
import java.io.PrintStream;
import java.nio.charset.StandardCharsets;
import java.util.*;

/**
 * 缓存一致性：并发下几种「更新顺序」会不会留下脏数据？可复现的演示。
 *
 * 运行（JDK 17+，单文件直接运行，不需要 Maven、Redis、MySQL）：
 *     java CacheConsistencyDemo.java
 *
 *  - Database：一个故意很慢的「数据库」，每次写入会追加一条 binlog（变更日志）
 *  - Cache：一个「缓存」（行为和 Redis 的 GET / SET / DEL 一样），可以模拟删除失败
 * 两个请求用两个线程并发执行，用 sleep 精确制造「最倒霉的时机」，所以每次运行结果都一样。
 *
 * 故事背景：商品 1 号原价 100 元，运营把它改成 200 元，同时有顾客在看这个商品。
 */
public class CacheConsistencyDemo {

    static final String KEY = "product:1:price";
    // 时间单位：毫秒。所有「慢」都是 50 毫秒的整数倍，输出时按 50 毫秒取整，结果稳定可复现
    static final int SLOW_WRITE_MS = 200;   // 写数据库比较慢（加锁、写日志、刷盘……）
    static final int PAUSE_MS = 300;        // 某个请求被「卡住」一会儿（GC 停顿、网络抖动、线程切换）
    static volatile long t0;

    static long nowMs() {
        return Math.round((System.nanoTime() - t0) / 1_000_000.0 / 50) * 50;
    }

    static synchronized void log(String who, String msg) {
        System.out.printf("   t=%4dms  %-10s %s%n", nowMs(), who, msg);
    }

    static void sleepMs(long ms) {
        try { Thread.sleep(ms); } catch (InterruptedException e) { Thread.currentThread().interrupt(); }
    }

    /** 模拟数据库：写入慢；每次写入都追加一条 binlog，给「订阅 binlog」的方案用 */
    static class Database {
        final Map<String, Integer> data = new HashMap<>();
        final List<Map.Entry<String, Integer>> binlog = new ArrayList<>();

        Database(int value) { data.put(KEY, value); }

        synchronized int read(String key) { return data.get(key); }

        void write(String key, int value, int costMs) {
            sleepMs(costMs);
            synchronized (this) {
                data.put(key, value);
                binlog.add(Map.entry(key, value));      // MySQL 每次提交事务都会写 binlog
                notifyAll();
            }
        }

        void write(String key, int value) { write(key, value, 0); }

        /** 等到出现第一条 binlog（模拟订阅者阻塞等待新变更） */
        synchronized Map.Entry<String, Integer> waitFirstBinlog() throws InterruptedException {
            while (binlog.isEmpty()) wait(2000);
            return binlog.get(0);
        }
    }

    /** 模拟 Redis：failDeletes > 0 时，接下来的几次 DEL 会失败（比如网络抖动、Redis 正在主从切换） */
    static class Cache {
        final Map<String, Integer> data = new HashMap<>();
        int failDeletes = 0;

        synchronized Integer get(String key) { return data.get(key); }

        synchronized void set(String key, int value) { data.put(key, value); }

        synchronized void delete(String key) {
            if (failDeletes > 0) {
                failDeletes--;
                throw new IllegalStateException("删除缓存失败：连接 Redis 超时");
            }
            data.remove(key);
        }
    }

    record Result(int db, Integer cache) {
        boolean ok() { return cache == null || cache == db; }
    }

    // ---------------------------------------------------------------------------
    // 读请求：标准的 Cache-Aside 读法（4.1 节讲过）
    // ---------------------------------------------------------------------------
    static int readThrough(Cache cache, Database db, String who, int pauseBeforeSetMs) {
        Integer v = cache.get(KEY);
        if (v != null) {
            log(who, "读缓存：命中 → " + v);
            return v;
        }
        int fromDb = db.read(KEY);
        log(who, "读缓存：没命中 → 读数据库 = " + fromDb);
        if (pauseBeforeSetMs > 0) {
            log(who, "……被卡住了 " + pauseBeforeSetMs + " 毫秒（比如 GC 停顿）");
            sleepMs(pauseBeforeSetMs);
        }
        cache.set(KEY, fromDb);
        log(who, "把 " + fromDb + " 写回缓存");
        return fromDb;
    }

    static Result run(String title, Database db, Cache cache, Runnable writer, Runnable reader) {
        String bar = "=".repeat(70);
        System.out.println("\n" + bar + "\n" + title + "\n" + bar);
        t0 = System.nanoTime();
        List<Thread> threads = new ArrayList<>();
        threads.add(new Thread(writer));
        if (reader != null) threads.add(new Thread(reader));
        threads.forEach(Thread::start);
        for (Thread t : threads) {
            try { t.join(); } catch (InterruptedException e) { throw new RuntimeException(e); }
        }
        int d = db.read(KEY);
        Integer c = cache.get(KEY);
        Result r = new Result(d, c);
        String verdict = r.ok()
                ? "✅ 一致（缓存" + (c == null ? "为空，下次读会加载新值" : "和数据库相同") + "）"
                : "❌ 脏数据！缓存和数据库不一样，而且会一直错到缓存过期";
        System.out.printf("   最终：数据库 = %d，缓存 = %s  %s%n", d, c == null ? "（空）" : c, verdict);
        return r;
    }

    // ---------------------------------------------------------------------------
    // 场景 1：先改数据库，再「更新」缓存（两个写请求并发）
    // ---------------------------------------------------------------------------
    static Result sceneUpdateCache() {
        Database db = new Database(100);
        Cache cache = new Cache();
        cache.set(KEY, 100);
        Runnable writerA = () -> {
            db.write(KEY, 150);
            log("写请求A", "改数据库为 150");
            log("写请求A", "……被卡住了 " + PAUSE_MS + " 毫秒");
            sleepMs(PAUSE_MS);
            cache.set(KEY, 150);
            log("写请求A", "更新缓存为 150");
        };
        Runnable writerB = () -> {
            sleepMs(50);
            db.write(KEY, 200);
            log("写请求B", "改数据库为 200");
            cache.set(KEY, 200);
            log("写请求B", "更新缓存为 200");
        };
        return run("场景 1：先改数据库，再「更新」缓存（A 改成 150，B 紧接着改成 200）", db, cache, writerA, writerB);
    }

    // ---------------------------------------------------------------------------
    // 场景 2：先删缓存，再改数据库（一写一读并发）
    // ---------------------------------------------------------------------------
    static Result sceneDeleteThenUpdate(boolean doubleDelete) {
        Database db = new Database(100);
        Cache cache = new Cache();
        cache.set(KEY, 100);
        Runnable writer = () -> {
            cache.delete(KEY);
            log("写请求A", "删缓存");
            db.write(KEY, 200, SLOW_WRITE_MS);
            log("写请求A", "改数据库为 200（写入花了 " + SLOW_WRITE_MS + " 毫秒）");
            if (doubleDelete) {
                log("写请求A", "等 " + PAUSE_MS + " 毫秒后再删一次（延迟双删）");
                sleepMs(PAUSE_MS);
                cache.delete(KEY);
                log("写请求A", "第二次删缓存");
            }
        };
        Runnable reader = () -> {
            sleepMs(50);
            readThrough(cache, db, "读请求B", 0);
        };
        String name = doubleDelete ? "场景 4：延迟双删（删缓存 → 改数据库 → 等一会儿 → 再删一次）"
                : "场景 2：先删缓存，再改数据库";
        return run(name, db, cache, writer, reader);
    }

    // ---------------------------------------------------------------------------
    // 场景 3：先改数据库，再删缓存（Cache-Aside 推荐做法），以及它的极端情况
    // ---------------------------------------------------------------------------
    static Result sceneUpdateThenDelete(boolean extreme, boolean doubleDelete) {
        Database db = new Database(100);
        Cache cache = new Cache();
        if (!extreme) cache.set(KEY, 100);   // 普通情况：缓存里有旧值
        // 极端情况：缓存刚好过期（是空的），读请求读完数据库后被卡住，迟迟没写回缓存
        Runnable writer = () -> {
            if (extreme) sleepMs(50);
            db.write(KEY, 200, extreme ? 0 : SLOW_WRITE_MS);
            log("写请求A", "改数据库为 200");
            cache.delete(KEY);
            log("写请求A", "删缓存");
            if (doubleDelete) {
                log("写请求A", "把「" + (PAUSE_MS + 200) + " 毫秒后再删一次」交给延迟任务");
                sleepMs(PAUSE_MS + 200);
                cache.delete(KEY);
                log("延迟任务", "第二次删缓存");
            }
        };
        Runnable reader = () -> {
            if (extreme) {
                readThrough(cache, db, "读请求B", PAUSE_MS);
            } else {
                sleepMs(50);
                readThrough(cache, db, "读请求B", 0);   // 这时读到的是旧缓存，只错这一小会儿
                sleepMs(SLOW_WRITE_MS);
                readThrough(cache, db, "读请求B", 0);   // A 删完缓存后再读，拿到新值
            }
        };
        String name = doubleDelete ? "场景 5：先改数据库再删缓存 + 延迟双删，专治场景 3b 的极端情况"
                : extreme ? "场景 3b：先改数据库，再删缓存，极端情况（缓存刚好过期 + 读请求被卡住）"
                : "场景 3a：先改数据库，再删缓存（Cache-Aside 推荐做法）";
        return run(name, db, cache, writer, reader);
    }

    // ---------------------------------------------------------------------------
    // 场景 6：删缓存失败了怎么办？订阅 binlog（Canal 思路）+ 重试
    // ---------------------------------------------------------------------------
    static Result sceneDeleteFails(boolean useBinlog) {
        Database db = new Database(100);
        Cache cache = new Cache();
        cache.set(KEY, 100);
        cache.failDeletes = 2;                // 接下来 2 次删除都会失败
        Runnable writer = () -> {
            db.write(KEY, 200);
            log("写请求A", "改数据库为 200");
            if (useBinlog) {
                log("写请求A", "业务代码不管缓存了，直接返回");
                return;
            }
            try {
                cache.delete(KEY);
            } catch (IllegalStateException e) {
                log("写请求A", "❗ " + e.getMessage() + "，没有重试，就这么算了");
            }
        };
        // 模拟 Canal：把自己伪装成 MySQL 的从库，实时拿到 binlog，
        // 每看到一条变更，就去删对应的缓存；删失败就退避重试，直到成功。
        // 真实项目里通常是：Canal / Debezium → Kafka → 「缓存清理服务」消费并删除。
        Runnable binlogSubscriber = () -> {
            Map.Entry<String, Integer> change;
            try { change = db.waitFirstBinlog(); } catch (InterruptedException e) { return; }
            sleepMs(50);                      // binlog 从主库传到订阅者，通常有几十毫秒的延迟
            log("binlog订阅", "收到 binlog：" + change.getKey() + " 变成了 " + change.getValue());
            for (int attempt = 1; attempt <= 5; attempt++) {
                try {
                    cache.delete(change.getKey());
                    log("binlog订阅", "第 " + attempt + " 次删缓存：成功");
                    return;
                } catch (IllegalStateException e) {
                    log("binlog订阅", "第 " + attempt + " 次删缓存：" + e.getMessage() + "，100 毫秒后重试");
                    sleepMs(100);
                }
            }
        };
        if (useBinlog) {
            return run("场景 6b：订阅 binlog 删缓存（Canal 思路），失败自动重试", db, cache, writer, binlogSubscriber);
        }
        return run("场景 6a：先改数据库再删缓存，但删缓存失败了", db, cache, writer, null);
    }

    static LinkedHashMap<String, Result> runAll() {
        LinkedHashMap<String, Result> results = new LinkedHashMap<>();
        results.put("1  先改库，再更新缓存", sceneUpdateCache());
        results.put("2  先删缓存，再改库", sceneDeleteThenUpdate(false));
        results.put("3a 先改库，再删缓存（推荐）", sceneUpdateThenDelete(false, false));
        results.put("3b 先改库再删缓存的极端情况", sceneUpdateThenDelete(true, false));
        results.put("4  延迟双删（先删缓存那一派）", sceneDeleteThenUpdate(true));
        results.put("5  先改库再删 + 延迟双删", sceneUpdateThenDelete(true, true));
        results.put("6a 删缓存失败、不重试", sceneDeleteFails(false));
        results.put("6b 订阅 binlog + 重试", sceneDeleteFails(true));
        return results;
    }

    public static void main(String[] args) {
        // 统一用 UTF-8 输出，避免 Windows 或某些终端下中文变成问号
        PrintStream out = new PrintStream(new FileOutputStream(FileDescriptor.out), true, StandardCharsets.UTF_8);
        // 预热：JVM 第一次执行某段代码时要加载类、即时编译，会慢几十毫秒，打乱我们精心安排的时间线。
        // 所以先不打印地完整跑一遍，再正式跑。
        System.setOut(new PrintStream(java.io.OutputStream.nullOutputStream()));
        runAll();
        System.setOut(out);
        LinkedHashMap<String, Result> results = runAll();
        String bar = "=".repeat(70);
        System.out.println("\n" + bar + "\n汇总\n" + bar);
        results.forEach((name, r) -> System.out.printf("   %s %-20s 数据库=%d  缓存=%s%n", r.ok() ? "✅" : "❌", name,
                r.db(), r.cache() == null ? "（空）" : r.cache()));
    }
}
