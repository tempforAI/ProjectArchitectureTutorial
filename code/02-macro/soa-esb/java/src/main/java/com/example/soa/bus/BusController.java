package com.example.soa.bus;

import com.example.soa.xml.XmlMessages;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Profile;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.*;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentLinkedDeque;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

/**
 * 企业服务总线（ESB）：所有系统之间的调用都经过它。它做四件事：
 *   1. 路由：调用方只说「我要调 inventory.reserve」，总线查路由表，知道该转给哪个系统、哪个地址；
 *   2. 协议转换：调用方说 JSON，ERP 只懂 XML，总线负责来回翻译；
 *   3. 统一日志：每一次调用都记下来，在一个地方就能看全公司的调用情况；
 *   4. 限流：同一时刻最多处理 bus-workers 个调用，其余排队。
 * 好处是集中，坏处也是集中：总线慢了、挂了、配错了，所有系统一起受影响。
 */
@RestController
@Profile("bus")
@RequestMapping("/bus")
class BusController {
    record Route(String system, String protocol, String operation) {}

    /** 路由表：服务名 → 哪个系统、用什么协议、对方的操作名 */
    private static final Map<String, Route> ROUTES = new LinkedHashMap<>();

    static {
        ROUTES.put("inventory.getProduct", new Route("erp", "xml", "getProduct"));
        ROUTES.put("inventory.reserve", new Route("erp", "xml", "reserve"));
        ROUTES.put("inventory.release", new Route("erp", "xml", "release"));
    }

    private static final Map<String, Integer> FAULT_STATUS = Map.of("NOT_FOUND", 404);

    private final Map<String, String> defaultEndpoints;
    /** 端点表：每个后端系统的地址。改这里，所有调用方立刻生效 */
    private final Map<String, String> endpoints = new ConcurrentHashMap<>();
    private final Deque<Map<String, Object>> messages = new ConcurrentLinkedDeque<>();
    private final int workerCount;
    private final Semaphore workers;
    private final AtomicInteger waiting = new AtomicInteger();
    private final AtomicInteger maxWaiting = new AtomicInteger();
    private final AtomicInteger total = new AtomicInteger();
    private volatile boolean up = true;
    private final HttpClient http = HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(3)).build();

    BusController(@Value("${soa.erp-url}") String erpUrl, @Value("${soa.bus-workers}") int workerCount) {
        this.defaultEndpoints = Map.of("erp", erpUrl + "/erp");
        this.endpoints.putAll(defaultEndpoints);
        this.workerCount = workerCount;
        this.workers = new Semaphore(workerCount, true);
    }

    @PostMapping("/call/{service}")
    ResponseEntity<Map<String, Object>> call(@PathVariable String service, @RequestBody Map<String, Object> body)
            throws InterruptedException {
        long started = System.currentTimeMillis();
        if (!up) return error(503, "总线不可用");
        Route route = ROUTES.get(service);
        if (route == null) return error(404, "总线上没有这个服务：" + service);

        maxWaiting.accumulateAndGet(waiting.incrementAndGet(), Math::max);
        boolean acquired = workers.tryAcquire(10, TimeUnit.SECONDS);   // 工人都在忙，就排队等
        waiting.decrementAndGet();
        if (!acquired) {
            log(service, started, 503);
            return error(503, "总线繁忙");
        }
        try {
            total.incrementAndGet();
            ResponseEntity<Map<String, Object>> resp;
            try {
                resp = forwardXml(endpoints.get(route.system()), route.operation(), body);
            } catch (Exception e) {
                resp = error(502, "后端系统不可达：" + route.system());
            }
            log(service, started, resp.getStatusCode().value());
            return resp;
        } finally {
            workers.release();
        }
    }

    /** JSON → XML，发给后端；XML → JSON，还给调用方 */
    private ResponseEntity<Map<String, Object>> forwardXml(String url, String operation, Map<String, Object> body)
            throws Exception {
        HttpRequest req = HttpRequest.newBuilder(URI.create(url)).timeout(Duration.ofSeconds(10))
                .header("Content-Type", "application/xml")
                .POST(HttpRequest.BodyPublishers.ofString(XmlMessages.toXml(operation, body))).build();
        HttpResponse<String> resp = http.send(req, HttpResponse.BodyHandlers.ofString());
        Map<String, Object> data = XmlMessages.fromXml(resp.body()).fields();
        if (resp.statusCode() == 200) return ResponseEntity.ok(data);
        // 后端返回了 <fault>：翻译成 JSON 的错误
        Map<String, Object> err = new LinkedHashMap<>();
        err.put("error", data.get("message"));
        err.put("code", data.get("code"));
        return ResponseEntity.status(FAULT_STATUS.getOrDefault(String.valueOf(data.get("code")), 502)).body(err);
    }

    private void log(String service, long started, int status) {
        long ms = System.currentTimeMillis() - started;
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("service", service);
        m.put("convert", "JSON→XML");
        m.put("ms", ms);
        m.put("status", status);
        messages.addLast(m);
        while (messages.size() > 50) messages.pollFirst();
        System.out.printf("[bus] %-22s JSON→%-5s %d %dms%n", service, "XML", status, ms);
    }

    private static ResponseEntity<Map<String, Object>> error(int status, String message) {
        return ResponseEntity.status(status).body(Map.of("error", message));
    }

    @GetMapping("/routes")
    Map<String, Object> routes() {
        return Map.of("endpoints", endpoints, "routes", ROUTES);
    }

    /** 运行时改地址：不用重启、不用改任何调用方 */
    @PutMapping("/endpoints/{system}")
    Map<String, String> changeEndpoint(@PathVariable String system, @RequestBody Map<String, String> body) {
        endpoints.put(system, body.get("url"));
        return Map.of("system", system, "url", body.get("url"));
    }

    @GetMapping("/messages")
    List<Map<String, Object>> messages(@RequestParam(defaultValue = "10") int limit) {
        List<Map<String, Object>> all = new ArrayList<>(messages);
        return all.subList(Math.max(0, all.size() - limit), all.size());
    }

    @GetMapping("/stats")
    Map<String, Object> stats() {
        return Map.of("workers", workerCount, "maxWaiting", maxWaiting.get(), "total", total.get(), "up", up);
    }

    @PostMapping("/admin/power")
    Map<String, Object> power(@RequestParam boolean up) {
        this.up = up;
        return Map.of("up", up);
    }

    @PostMapping("/admin/reset")
    Map<String, String> reset() {
        endpoints.clear();
        endpoints.putAll(defaultEndpoints);
        messages.clear();
        up = true;
        maxWaiting.set(0);
        total.set(0);
        return Map.of("message", "总线已重置");
    }
}
