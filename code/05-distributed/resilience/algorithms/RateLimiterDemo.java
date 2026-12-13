import java.io.PrintStream;
import java.nio.charset.StandardCharsets;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

/**
 * 三种限流算法：固定窗口、滑动窗口、令牌桶。单文件可运行：java RateLimiterDemo.java
 *
 * 对应正文：chapters/05-distributed/05-rate-limit-circuit-breaker.md 的 5.5.3 节
 *
 * 为了让每次运行结果都一样，这里不用真实时间，而是把「请求到达的时刻」直接传进去（单位：毫秒，用整数避免浮点误差）。
 * 真实代码里把 now 换成 System.nanoTime() / 1_000_000 就行，Python 版是 time.monotonic_ns() // 1_000_000。
 * 单机限流这样写就够了（生产上可以直接用 Guava RateLimiter、Resilience4j RateLimiter、Sentinel）；
 * 多台机器共享一个限额时，把状态放进 Redis，用 Lua 脚本保证原子（正文有写法）。
 */
public class RateLimiterDemo {

    interface Limiter {
        boolean allow(long now);
    }

    /** 固定窗口：每个整秒一个计数器，超过 limit 就拒绝。最简单，但窗口交界处会放过 2 倍流量 */
    static class FixedWindow implements Limiter {
        final int limit;
        final long window;
        long currentWindow = -1;
        int count = 0;

        FixedWindow(int limit) {
            this.limit = limit;
            this.window = 1000;
        }

        public boolean allow(long now) {
            long w = now / window;                 // 现在属于第几个窗口
            if (w != currentWindow) {              // 进入新窗口，计数清零
                currentWindow = w;
                count = 0;
            }
            if (count < limit) {
                count++;
                return true;
            }
            return false;
        }
    }

    /** 滑动窗口（日志版）：记下最近一个窗口内每个请求的时间，任意时刻往回看 1 秒都不超过 limit */
    static class SlidingWindowLog implements Limiter {
        final int limit;
        final long window = 1000;
        final Deque<Long> log = new ArrayDeque<>();

        SlidingWindowLog(int limit) {
            this.limit = limit;
        }

        public boolean allow(long now) {
            while (!log.isEmpty() && log.peekFirst() <= now - window) {   // 扔掉 1 秒以前的记录
                log.pollFirst();
            }
            if (log.size() < limit) {
                log.addLast(now);
                return true;
            }
            return false;
        }
    }

    /** 令牌桶：桶里最多 capacity 个令牌，每秒补 rate 个；请求拿到令牌才放行。允许一定的突发 */
    static class TokenBucket implements Limiter {
        final int capacity;
        final int ratePerSecond;
        double tokens;          // 一开始是满的
        long last = 0;

        TokenBucket(int capacity, int ratePerSecond) {
            this.capacity = capacity;
            this.ratePerSecond = ratePerSecond;
            this.tokens = capacity;
        }

        public boolean allow(long now) {
            // 不用后台线程定时加令牌：每次请求来时，按流逝的时间一次性补上（惰性计算）
            tokens = Math.min(capacity, tokens + (now - last) * ratePerSecond / 1000.0);
            last = now;
            if (tokens >= 1) {
                tokens -= 1;
                return true;
            }
            return false;
        }
    }

    static void run(String title, List<Long> times) {
        System.out.println("\n" + "=".repeat(64) + "\n" + title + "\n" + "=".repeat(64));
        Map<String, Limiter> limiters = new LinkedHashMap<>();
        limiters.put("固定窗口", new FixedWindow(5));
        limiters.put("滑动窗口", new SlidingWindowLog(5));
        limiters.put("令牌桶", new TokenBucket(5, 5));
        Map<String, List<Boolean>> passed = new LinkedHashMap<>();
        limiters.forEach((name, lim) -> passed.put(name, times.stream().map(lim::allow).toList()));
        // 按到达时刻分组打印：同一时刻来了几个，每种算法各放行了几个
        Map<Long, List<Integer>> groups = new LinkedHashMap<>();
        for (int i = 0; i < times.size(); i++) groups.computeIfAbsent(times.get(i), k -> new ArrayList<>()).add(i);
        groups.forEach((t, idx) -> {
            String counts = limiters.keySet().stream()
                    .map(name -> name + " " + idx.stream().filter(i -> passed.get(name).get(i)).count())
                    .collect(Collectors.joining("，"));
            System.out.printf("   %.1f 秒 来 %2d 个 → 放行：%s%n", t / 1000.0, idx.size(), counts);
        });
        String total = limiters.keySet().stream()
                .map(name -> name + " " + passed.get(name).stream().filter(b -> b).count())
                .collect(Collectors.joining("，"));
        System.out.printf("   合计 %d 个 → 放行：%s%n", times.size(), total);
    }

    static List<Long> repeat(long t, int n) {
        List<Long> r = new ArrayList<>();
        for (int i = 0; i < n; i++) r.add(t);
        return r;
    }

    public static void main(String[] args) {
        System.setOut(new PrintStream(System.out, true, StandardCharsets.UTF_8));
        System.out.println("规则：每秒最多 5 个请求（令牌桶：容量 5，每秒补 5 个）");

        List<Long> t1 = repeat(900, 5);
        t1.addAll(repeat(1100, 5));
        run("1) 窗口交界：0.9 秒来 5 个，1.1 秒又来 5 个（0.2 秒内 10 个）", t1);

        List<Long> t2 = repeat(0, 20);
        for (int i = 1; i <= 10; i++) t2.add(100L * i);
        run("2) 突发流量：0 秒一下子来 20 个，之后每 0.1 秒来 1 个", t2);

        List<Long> t3 = new ArrayList<>();
        for (int i = 0; i < 10; i++) t3.add(200L * i);
        run("3) 平稳流量：每 0.2 秒来 1 个，共 2 秒", t3);
    }
}
