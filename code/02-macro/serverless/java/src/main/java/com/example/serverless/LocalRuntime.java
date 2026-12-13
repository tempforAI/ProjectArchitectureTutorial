package com.example.serverless;

import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.function.Function;

import org.springframework.boot.Banner;
import org.springframework.boot.WebApplicationType;
import org.springframework.boot.builder.SpringApplicationBuilder;
import org.springframework.cloud.function.context.FunctionCatalog;
import org.springframework.context.ConfigurableApplicationContext;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;

/**
 * 本地「函数平台」模拟器：在你的电脑上演示 Serverless 平台替你做的那些事。
 *
 * 它模拟了：
 *   实例池：每个函数有若干个实例，一个实例同一时刻只处理一个请求
 *   冷启动：没有空闲实例时，新开一个实例。这里是真的新建一个 Spring 容器，你能看到 Java 冷启动有多慢
 *   热启动：有空闲实例就直接复用，容器里的单例和字段都还在
 *   空闲回收：实例太久没用就被平台回收（用虚拟时钟快进，不用真等）
 *   三种触发器：HTTP（API 网关）、队列（SQS 批量 + 部分失败重试）、定时（EventBridge）
 *   计费：按「内存 GB × 执行秒数」和请求次数算钱
 *
 * 用法：
 *   java -jar target/serverless-demo-1.0.0.jar demo
 *   java -jar target/serverless-demo-1.0.0.jar serve --port 8080
 *   java -jar target/serverless-demo-1.0.0.jar bill --requests 10000000 --avg-ms 120 --memory 512
 *
 * 价格只是示意（参考 AWS Lambda 公开价格的量级），真实价格以云厂商官网为准。
 */
public class LocalRuntime {
    /** 函数清单：名字 → {内存 MB, 超时秒数}。相当于 serverless.yml / template.yaml 里的配置 */
    static final Map<String, int[]> FUNCTIONS = Map.of(
            "createOrder", new int[]{512, 10},
            "sendOrderSms", new int[]{128, 30},
            "dailyReport", new int[]{256, 60});

    // 示意价格（美元）：每百万次请求 0.20，每 GB·秒 0.0000166667；每月免费 100 万次请求和 40 万 GB·秒
    static final double PRICE_PER_MILLION_REQUESTS = 0.20;
    static final double PRICE_PER_GB_SECOND = 0.0000166667;
    static final long FREE_REQUESTS = 1_000_000;
    static final double FREE_GB_SECONDS = 400_000;
    // 对比：一台 2 核 4G 的云服务器每月约 35 美元，为了高可用至少要两台
    static final double SERVER_MONTHLY = 35.0;
    static final int SERVER_COUNT = 2;

    static final ObjectMapper JSON = new ObjectMapper();

    /** 一个函数实例：可以理解成平台替你开的一个小容器，这里就是一个 Spring 容器 */
    static final class Instance {
        final int no;
        final ConfigurableApplicationContext ctx;
        final Function<Map<String, Object>, Map<String, Object>> fn;
        final long initMs;
        volatile boolean busy = true;
        volatile long lastUsed;

        Instance(int no, ConfigurableApplicationContext ctx, Function<Map<String, Object>, Map<String, Object>> fn,
                 long initMs, long now) {
            this.no = no;
            this.ctx = ctx;
            this.fn = fn;
            this.initMs = initMs;
            this.lastUsed = now;
        }
    }

    public record Report(String function, int instance, boolean cold, long initMs, double durationMs, long billedMs,
                         int memoryMb) {}

    public record Result(Map<String, Object> output, Report report) {}

    private final long idleTimeoutMs;
    private final boolean quiet;
    private final Map<String, List<Instance>> pools = new LinkedHashMap<>();
    private int counter;
    private long virtualOffsetMs;
    // 统计
    private int invocations;
    private int coldStarts;
    private double gbSeconds;
    private final Map<String, int[]> byFunction = new LinkedHashMap<>();

    LocalRuntime(long idleTimeoutSeconds, boolean quiet) {
        this.idleTimeoutMs = idleTimeoutSeconds * 1000;
        this.quiet = quiet;
        FUNCTIONS.keySet().forEach(n -> pools.put(n, new ArrayList<>()));
    }

    synchronized long now() {
        return System.currentTimeMillis() + virtualOffsetMs;
    }

    /** 快进时间：模拟「很久没人访问」 */
    synchronized void fastForward(long seconds) {
        virtualOffsetMs += seconds * 1000;
    }

    /** 回收空闲太久的实例 */
    private void reclaim(String name) {
        List<Instance> pool = pools.get(name);
        List<Instance> dead = pool.stream().filter(i -> !i.busy && now() - i.lastUsed >= idleTimeoutMs).toList();
        for (Instance i : dead) {
            if (!quiet) {
                System.out.printf("    （平台回收了 %s 的实例 #%d：空闲超过 %d 分钟）%n", name, i.no, idleTimeoutMs / 60000);
            }
            i.ctx.close();
        }
        pool.removeAll(dead);
    }

    /**
     * 冷启动的本质：新开一个实例。对 Java 来说，就是启动一个新的 Spring 容器，
     * 扫描类、创建 Bean、执行初始化，这一步往往要几百毫秒到几秒。
     * spring.cloud.function.definition 告诉 Spring Cloud Function：这个实例只跑哪个函数。
     */
    @SuppressWarnings("unchecked")
    private Function<Map<String, Object>, Map<String, Object>> lookup(ConfigurableApplicationContext ctx, String name) {
        FunctionCatalog catalog = ctx.getBean(FunctionCatalog.class);
        return (Function<Map<String, Object>, Map<String, Object>>) (Object) catalog.lookup(Function.class, name);
    }

    private ConfigurableApplicationContext boot(String name) {
        // 打成可执行 jar 后，Spring Boot 要用自己的类加载器找配置；HTTP 服务器的线程默认不是它，这里统一设一下
        Thread.currentThread().setContextClassLoader(FunctionsApplication.class.getClassLoader());
        return new SpringApplicationBuilder(FunctionsApplication.class)
                .web(WebApplicationType.NONE)
                .bannerMode(Banner.Mode.OFF)
                .logStartupInfo(false)
                .properties("spring.cloud.function.definition=" + name,
                        "spring.main.lazy-initialization=true",   // 只创建这个函数用到的 Bean
                        "logging.level.root=WARN")
                .run();
    }

    public Result invoke(String name, Map<String, Object> event) {
        int[] cfg = FUNCTIONS.get(name);
        Instance inst = null;
        int no = 0;
        synchronized (this) {
            reclaim(name);
            for (Instance i : pools.get(name)) {
                if (!i.busy) {
                    inst = i;
                    inst.busy = true;
                    break;
                }
            }
            if (inst == null) {
                no = ++counter;
            }
        }
        boolean cold = inst == null;
        if (cold) {
            long t0 = System.nanoTime();
            ConfigurableApplicationContext ctx = boot(name);
            Function<Map<String, Object>, Map<String, Object>> fn = lookup(ctx, name);
            long initMs = (System.nanoTime() - t0) / 1_000_000;
            inst = new Instance(no, ctx, fn, initMs, now());
            synchronized (this) {
                pools.get(name).add(inst);
            }
        }

        long t0 = System.nanoTime();
        Map<String, Object> out;
        try {
            out = inst.fn.apply(event);
        } finally {
            inst.busy = false;
            inst.lastUsed = now();
        }
        double durationMs = (System.nanoTime() - t0) / 1_000_000.0;

        // 计费：按毫秒向上取整；费用 = 内存(GB) × 计费时长(秒)
        long billedMs = (long) Math.ceil(durationMs);
        double gbs = cfg[0] / 1024.0 * billedMs / 1000.0;
        synchronized (this) {
            invocations++;
            coldStarts += cold ? 1 : 0;
            gbSeconds += gbs;
            int[] f = byFunction.computeIfAbsent(name, k -> new int[2]);
            f[0]++;
            f[1] += cold ? 1 : 0;
        }
        Report r = new Report(name, inst.no, cold, cold ? inst.initMs : 0, durationMs, billedMs, cfg[0]);
        if (!quiet) {
            String kind = cold ? "冷启动 Init " + inst.initMs + " ms" : "热启动";
            System.out.printf("  REPORT %-12s 实例#%-2d %-18s Duration %6.1f ms  Billed %d ms  Memory %d MB%n",
                    name, inst.no, kind, durationMs, billedMs, cfg[0]);
        }
        return new Result(out, r);
    }

    // ------------------------------------------------------------------ 三种触发器

    /** HTTP 触发器：把 HTTP 请求包装成 API 网关的事件格式（这里是 2.0 版的简化形态） */
    public Result http(String method, String path, Map<String, Object> body) throws IOException {
        Map<String, Object> event = new LinkedHashMap<>();
        event.put("version", "2.0");
        event.put("routeKey", method + " " + path);
        event.put("rawPath", path);
        event.put("headers", Map.of("content-type", "application/json"));
        event.put("requestContext", Map.of("http", Map.of("method", method, "path", path)));
        event.put("body", body == null ? null : JSON.writeValueAsString(body));
        event.put("isBase64Encoded", false);
        return invoke("createOrder", event);
    }

    /** 队列触发器：一批最多 10 条交给函数；函数报告失败的那几条放回队列，下一轮重试 */
    @SuppressWarnings("unchecked")
    public void drainQueue(String queue, String function, int maxRounds) {
        for (int round = 1; round <= maxRounds; round++) {
            List<Map<String, Object>> batch = Cloud.take(queue, 10);
            if (batch.isEmpty()) {
                return;
            }
            Map<String, Object> out = invoke(function, Map.of("Records", batch)).output();
            Set<Object> failedIds = new HashSet<>();
            for (Map<String, Object> f : (List<Map<String, Object>>) out.get("batchItemFailures")) {
                failedIds.add(f.get("itemIdentifier"));
            }
            List<Map<String, Object>> failed = batch.stream().filter(r -> failedIds.contains(r.get("messageId"))).toList();
            if (!failed.isEmpty()) {
                if (round < maxRounds) {
                    System.out.printf("    （第 %d 轮：%d 条里 %d 条失败，只把这 %d 条放回队列重试）%n",
                            round, batch.size(), failed.size(), failed.size());
                    Cloud.putBack(queue, failed);
                } else {
                    System.out.printf("    （重试 %d 轮还失败，%d 条消息进入死信队列，等人工处理）%n", maxRounds, failed.size());
                }
            }
        }
    }

    /** 定时触发器：到点了，平台发一个 Scheduled Event 给函数 */
    public Map<String, Object> schedule(String function) {
        Map<String, Object> event = new LinkedHashMap<>();
        event.put("source", "aws.events");
        event.put("detail-type", "Scheduled Event");
        event.put("time", OffsetDateTime.now(ZoneOffset.UTC).truncatedTo(ChronoUnit.SECONDS).toString());
        event.put("detail", Map.of());
        return invoke(function, event).output();
    }

    // ------------------------------------------------------------------ 账单

    static void printBill(long requests, double avgMs, int memoryMb) {
        double gbs = requests * (memoryMb / 1024.0) * Math.ceil(avgMs) / 1000.0;
        double requestCost = Math.max(0, requests - FREE_REQUESTS) / 1_000_000.0 * PRICE_PER_MILLION_REQUESTS;
        double computeCost = Math.max(0, gbs - FREE_GB_SECONDS) * PRICE_PER_GB_SECOND;
        double fn = Math.round((requestCost + computeCost) * 100) / 100.0;
        double server = SERVER_MONTHLY * SERVER_COUNT;
        System.out.printf("  每月 %,13d 次 × %s ms × %d MB：函数约 $%,9.2f，%d 台常驻服务器约 $%,.2f  → %s%n",
                requests, fmt(avgMs), memoryMb, fn, SERVER_COUNT, server, fn < server ? "函数更省" : "服务器更省");
    }

    private static String fmt(double d) {
        return d == Math.rint(d) ? String.valueOf((long) d) : String.valueOf(d);
    }

    // ------------------------------------------------------------------ 演示

    @SuppressWarnings("unchecked")
    private Map<String, Object> order(int pid, int qty, String phone) throws IOException {
        Result r = http("POST", "/orders", Map.of("productId", pid, "quantity", qty, "phone", phone));
        Map<String, Object> body = new LinkedHashMap<>(JSON.readValue((String) r.output().get("body"), Map.class));
        body.put("instanceNo", r.report().instance());
        return body;
    }

    static void demo() throws Exception {
        Cloud.reset();
        LocalRuntime rt = new LocalRuntime(900, false);

        System.out.println("\n=== 1. 第一个请求：冷启动（真的启动一个 Spring 容器）===");
        Map<String, Object> o = rt.order(1, 1, "13800000001");
        System.out.printf("  订单 %s，落在实例#%s，是这个实例处理的第 %s 个请求%n",
                o.get("orderId"), o.get("instanceNo"), o.get("invocationsInThisInstance"));

        System.out.println("\n=== 2. 接着来 4 个请求：热启动，复用同一个实例，实例里的字段还在 ===");
        for (int i = 0; i < 4; i++) {
            o = rt.order(2, 1, "1380000000" + (i + 2));
        }
        System.out.printf("  最后一个订单落在实例#%s，这个实例已经处理了 %s 个请求%n",
                o.get("instanceNo"), o.get("invocationsInThisInstance"));

        System.out.println("\n=== 3. 突然来了 6 个并发请求：一个实例忙不过来，平台自动扩容（新实例都要冷启动）===");
        ExecutorService pool = Executors.newFixedThreadPool(6);
        List<Future<Map<String, Object>>> futures = new ArrayList<>();
        for (int i = 0; i < 6; i++) {
            final int k = i;
            futures.add(pool.submit(() -> rt.order(3, 1, "1390000000" + k)));
        }
        Set<Object> used = new TreeSet<>();
        for (Future<Map<String, Object>> f : futures) {
            used.add(f.get().get("instanceNo"));
        }
        pool.shutdown();
        System.out.printf("  6 个请求分布在实例 %s，当前一共 %d 个实例%n", used, rt.pools.get("createOrder").size());

        System.out.println("\n=== 4. 快进 20 分钟，没有任何请求：实例被回收，缩容到 0 ===");
        rt.fastForward(20 * 60);
        o = rt.order(1, 2, "abc"); // 故意填一个错误的手机号，第 5 步会用到
        System.out.printf("  订单 %s：又是冷启动，新实例#%s 的计数从头开始：第 %s 个请求%n",
                o.get("orderId"), o.get("instanceNo"), o.get("invocationsInThisInstance"));

        System.out.printf("%n=== 5. 队列触发：%d 条短信消息，每批最多 10 条交给函数，其中 1 条手机号不对 ===%n",
                Cloud.size("order-sms"));
        rt.drainQueue("order-sms", "sendOrderSms", 3);

        System.out.println("\n=== 6. 定时触发：每天 0 点的销售日报 ===");
        rt.schedule("dailyReport");

        System.out.println("\n=== 7. 账单 ===");
        System.out.printf("  本次演示：调用 %d 次，冷启动 %d 次，共 %.3f GB·秒，按示意价格约 $%.6f%n",
                rt.invocations, rt.coldStarts, rt.gbSeconds,
                rt.gbSeconds * PRICE_PER_GB_SECOND + rt.invocations * PRICE_PER_MILLION_REQUESTS / 1e6);
        rt.byFunction.forEach((n, f) -> System.out.printf("    %-12s 调用 %2d 次，其中冷启动 %d 次%n", n, f[0], f[1]));
        System.out.println("  换算成一个月（每次 120 ms、512 MB，价格为示意，以官网为准）：");
        for (long n : new long[]{100_000, 10_000_000, 100_000_000, 300_000_000}) {
            printBill(n, 120, 512);
        }
        rt.pools.values().forEach(p -> p.forEach(i -> i.ctx.close()));
    }

    // ------------------------------------------------------------------ HTTP 触发器

    @SuppressWarnings("unchecked")
    static void serve(int port) throws IOException {
        LocalRuntime rt = new LocalRuntime(900, false);
        HttpServer server = HttpServer.create(new InetSocketAddress(port), 0);
        server.setExecutor(Executors.newFixedThreadPool(16));
        server.createContext("/", ex -> {
            try {
                String path = ex.getRequestURI().getPath();
                String method = ex.getRequestMethod();
                byte[] raw;
                try (InputStream in = ex.getRequestBody()) {
                    raw = in.readAllBytes();
                }
                Map<String, Object> body = raw.length == 0 ? Map.of() : JSON.readValue(raw, Map.class);
                if (method.equals("POST") && path.equals("/orders")) {
                    Result r = rt.http("POST", "/orders", body);
                    ex.getResponseHeaders().add("X-Cold-Start", String.valueOf(r.report().cold()));
                    send(ex, ((Number) r.output().get("statusCode")).intValue(), (String) r.output().get("body"));
                    // 队列里的短信消息，交给后台线程去触发 sendOrderSms，HTTP 响应不用等它
                    new Thread(() -> rt.drainQueue("order-sms", "sendOrderSms", 3)).start();
                } else if (method.equals("POST") && path.equals("/report")) {
                    send(ex, 200, JSON.writeValueAsString(rt.schedule("dailyReport")));
                } else if (method.equals("POST") && path.equals("/admin/fast-forward")) {
                    int minutes = ((Number) body.getOrDefault("minutes", 20)).intValue();
                    rt.fastForward(minutes * 60L);
                    send(ex, 200, JSON.writeValueAsString(Map.of("fastForwardedMinutes", minutes)));
                } else if (method.equals("GET") && path.equals("/stats")) {
                    Map<String, Object> s = new LinkedHashMap<>();
                    synchronized (rt) {
                        s.put("invocations", rt.invocations);
                        s.put("coldStarts", rt.coldStarts);
                        s.put("gbSeconds", Math.round(rt.gbSeconds * 10000) / 10000.0);
                        Map<String, Object> inst = new LinkedHashMap<>();
                        rt.pools.forEach((k, v) -> inst.put(k, v.size()));
                        s.put("instances", inst);
                    }
                    send(ex, 200, JSON.writeValueAsString(s));
                } else {
                    send(ex, 404, "{\"detail\":\"not found\"}");
                }
            } catch (Exception e) {
                e.printStackTrace();
                send(ex, 500, "{\"detail\":\"" + e.getClass().getSimpleName() + "\"}");
            }
        });
        server.start();
        System.out.printf("本地函数平台已启动：http://localhost:%d  （POST /orders、POST /report、GET /stats、POST /admin/fast-forward）%n",
                port);
    }

    private static void send(HttpExchange ex, int status, String body) throws IOException {
        byte[] data = body.getBytes(StandardCharsets.UTF_8);
        ex.getResponseHeaders().add("Content-Type", "application/json; charset=utf-8");
        ex.sendResponseHeaders(status, data.length);
        try (OutputStream out = ex.getResponseBody()) {
            out.write(data);
        }
    }

    // ------------------------------------------------------------------ 入口

    public static void main(String[] args) throws Exception {
        String cmd = args.length > 0 ? args[0] : "demo";
        Map<String, String> opts = new LinkedHashMap<>();
        for (int i = 1; i + 1 < args.length; i += 2) {
            opts.put(args[i].replaceFirst("^--", ""), args[i + 1]);
        }
        switch (cmd) {
            case "demo" -> demo();
            case "serve" -> serve(Integer.parseInt(opts.getOrDefault("port", "8080")));
            case "bill" -> printBill(Long.parseLong(opts.get("requests")),
                    Double.parseDouble(opts.getOrDefault("avg-ms", "100")),
                    Integer.parseInt(opts.getOrDefault("memory", "512")));
            default -> System.out.println("用法：demo | serve --port 8080 | bill --requests N --avg-ms 120 --memory 512");
        }
    }
}
