package com.example.registry;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.cloud.client.discovery.DiscoveryClient;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.client.RestClient;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

@RestController
public class InventoryController {

    /** 演示用的库存数据，每个实例各有一份（真实项目里是数据库） */
    private static final Map<String, Integer> STOCK = Map.of("sku-1", 120, "sku-2", 8, "sku-3", 0);

    private final InventoryProperties props;
    private final HealthSwitch healthSwitch;
    private final DiscoveryClient discoveryClient;
    private final RestClient lbClient;
    private final String instanceId;

    public InventoryController(InventoryProperties props, HealthSwitch healthSwitch, DiscoveryClient discoveryClient,
                               RestClient.Builder lbBuilder,
                               @Value("${spring.cloud.consul.discovery.instance-id}") String instanceId) {
        this.props = props;
        this.healthSwitch = healthSwitch;
        this.discoveryClient = discoveryClient;
        this.lbClient = lbBuilder.build();
        this.instanceId = instanceId;
    }

    // ---------------- 1. 作为「服务提供者」：查库存 ----------------

    @GetMapping("/stock/{sku}")
    public Map<String, Object> stock(@PathVariable String sku) {
        int stock = STOCK.getOrDefault(sku, 0);
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("sku", sku);
        m.put("stock", stock);
        m.put("low_stock", stock < props.getLowStockThreshold());   // 阈值来自配置中心
        m.put("flash_sale", props.isFlashSaleEnabled());             // 开关来自配置中心
        m.put("banner", props.getBanner());
        m.put("instance", instanceId);
        return m;
    }

    /** 当前生效的配置：改完 Consul 里的值，再调这个接口，就能看到它变了 */
    @GetMapping("/config")
    public Map<String, Object> config() {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("low_stock_threshold", props.getLowStockThreshold());
        m.put("flash_sale_enabled", props.isFlashSaleEnabled());
        m.put("banner", props.getBanner());
        m.put("instance", instanceId);
        return m;
    }

    /** 演示用：把自己弄成「不健康」或恢复。status=down / up */
    @PostMapping("/admin/health")
    public Map<String, Object> setHealth(@RequestParam String status) {
        healthSwitch.set(!"down".equalsIgnoreCase(status));
        return Map.of("instance", instanceId, "healthy", healthSwitch.isUp());
    }

    // ---------------- 2. 作为「服务调用者」：发现 + 调用 ----------------

    /** 问注册中心：某个服务现在有哪些「健康」的实例（配置了 query-passing: true，不健康的不会返回） */
    @GetMapping("/discovery/{service}")
    public List<Map<String, Object>> discover(@PathVariable String service) {
        return discoveryClient.getInstances(service).stream()
                .map(i -> Map.<String, Object>of(
                        "id", i.getInstanceId(),
                        "address", i.getHost() + ":" + i.getPort(),
                        "lang", i.getMetadata().getOrDefault("lang", "?")))
                .toList();
    }

    /** 用服务名调用库存服务：不写任何 IP，由注册中心 + 负载均衡器决定这次打到哪个实例 */
    @GetMapping("/call/stock/{sku}")
    public ResponseEntity<Map<String, Object>> callStock(@PathVariable String sku) {
        @SuppressWarnings("unchecked")
        Map<String, Object> resp = lbClient.get()
                .uri("http://inventory-service/stock/{sku}", sku)
                .retrieve()
                .body(Map.class);
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("caller", instanceId);
        m.put("response", resp);
        return ResponseEntity.ok(m);
    }
}
