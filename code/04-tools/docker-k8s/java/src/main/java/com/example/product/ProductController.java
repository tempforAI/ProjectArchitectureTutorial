package com.example.product;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.net.InetAddress;
import java.util.LinkedHashMap;
import java.util.Map;

@RestController
public class ProductController {

    // 主机名：在 K8s 里就是 Pod 名，比如 product-java-7c9d8f6b5-x2k4p，能看出请求落到了哪个副本
    private static final String HOSTNAME = hostname();

    private static final Map<String, Map<String, Object>> PRODUCTS = Map.of(
            "1001", Map.of("name", "机械键盘", "price", 299, "stock", 8),
            "1002", Map.of("name", "无线鼠标", "price", 99, "stock", 120));

    private final AppProperties props;
    private final TrafficSwitch trafficSwitch;

    public ProductController(AppProperties props, TrafficSwitch trafficSwitch) {
        this.props = props;
        this.trafficSwitch = trafficSwitch;
    }

    @GetMapping("/api/products/{id}")
    public ResponseEntity<Map<String, Object>> product(@PathVariable String id) {
        Map<String, Object> p = PRODUCTS.get(id);
        if (p == null) {
            return ResponseEntity.status(404).body(Map.of("error", "not_found", "id", id));
        }
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("id", id);
        body.putAll(p);
        body.put("low_stock", (int) p.get("stock") < props.lowStockThreshold());
        body.put("banner", props.promoBanner());
        body.put("served_by", HOSTNAME);
        body.put("version", props.version());
        body.put("lang", "java");
        return ResponseEntity.ok(body);
    }

    /** 看看「这个容器拿到了什么配置」，排查 ConfigMap 有没有生效时特别有用 */
    @GetMapping("/api/info")
    public Map<String, Object> info() {
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("hostname", HOSTNAME);
        body.put("version", props.version());
        body.put("lang", "java");
        body.put("promo_banner", props.promoBanner());
        body.put("low_stock_threshold", props.lowStockThreshold());
        // 密码只说「有没有配」，不回显内容
        body.put("db_password_set", props.dbPassword() != null && !props.dbPassword().isBlank());
        // JVM 看到的 CPU 和内存上限：Java 17 能识别容器的 limits，不会把宿主机 64 核当成自己的
        body.put("cpus", Runtime.getRuntime().availableProcessors());
        body.put("max_heap_mb", Runtime.getRuntime().maxMemory() / 1024 / 1024);
        return body;
    }

    /**
     * 故意烧一会儿 CPU，用来演示 HPA：压测这个接口，CPU 升上去，K8s 就会自动加副本。
     * 真实业务里对应的是「大促时下单、算价格这些计算变多了」。
     */
    @GetMapping("/api/work")
    public Map<String, Object> work(@RequestParam(defaultValue = "100") long ms) {
        long end = System.nanoTime() + Math.min(ms, 2000) * 1_000_000;
        long x = 0;
        while (System.nanoTime() < end) {
            x += System.nanoTime() % 7;
        }
        return Map.of("burned_ms", ms, "served_by", HOSTNAME, "checksum", x % 1000);
    }

    /** 手动让本实例「暂停接客」或「恢复接客」，用来观察 readiness 的效果 */
    @PostMapping("/admin/ready")
    public Map<String, Object> setReady(@RequestParam boolean value) {
        trafficSwitch.setManualOff(!value);
        return Map.of("ready", value, "hostname", HOSTNAME);
    }

    private static String hostname() {
        String env = System.getenv("HOSTNAME");
        if (env != null && !env.isBlank()) {
            return env;
        }
        try {
            return InetAddress.getLocalHost().getHostName();
        } catch (Exception e) {
            return "unknown";
        }
    }
}
