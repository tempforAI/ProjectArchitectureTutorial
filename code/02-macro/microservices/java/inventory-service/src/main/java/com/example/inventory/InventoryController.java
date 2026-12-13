package com.example.inventory;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.web.bind.annotation.*;

import java.util.List;
import java.util.Map;

/**
 * 库存服务对外公开的 HTTP 接口。这些接口就是它和别的服务之间的「合同」：
 * 只要合同不变，库存服务内部怎么改、用什么数据库、用什么语言重写，订单服务都不用管。
 */
@RestController
public class InventoryController {
    private static final Logger log = LoggerFactory.getLogger(InventoryController.class);

    private final InventoryService service;
    private final Chaos chaos;

    public InventoryController(InventoryService service, Chaos chaos) {
        this.service = service;
        this.chaos = chaos;
    }

    @GetMapping("/inventory")
    public List<Map<String, Object>> list() {
        return service.listStock();
    }

    @GetMapping("/inventory/{productId}")
    public Map<String, Object> get(@PathVariable long productId) {
        return service.getStock(productId);
    }

    public record ReserveRequest(String orderRef, long productId, int quantity) {}

    @PostMapping("/inventory/reserve")
    public Map<String, Object> reserve(@RequestBody ReserveRequest req,
                                       @RequestHeader(value = "X-Request-Id", defaultValue = "-") String requestId) {
        // 打印请求编号：同一个下单请求在网关、订单服务、库存服务的日志里是同一个编号，排查问题时靠它串起来
        log.info("[{}] 预留库存 orderRef={} productId={} quantity={}", requestId, req.orderRef(), req.productId(),
                req.quantity());
        chaos.maybeMisbehave();
        return service.reserve(req.orderRef(), req.productId(), req.quantity());
    }

    public record ReleaseRequest(String orderRef) {}

    @PostMapping("/inventory/release")
    public Map<String, Object> release(@RequestBody ReleaseRequest req,
                                       @RequestHeader(value = "X-Request-Id", defaultValue = "-") String requestId) {
        log.info("[{}] 释放库存（补偿） orderRef={}", requestId, req.orderRef());
        return service.release(req.orderRef());
    }

    public record ChaosRequest(int delayMs, double failRate) {}

    @PostMapping("/admin/chaos")
    public Map<String, Object> setChaos(@RequestBody ChaosRequest req) {
        chaos.set(req.delayMs(), req.failRate());
        return Map.of("delayMs", chaos.getDelayMs(), "failRate", chaos.getFailRate());
    }

    @PostMapping("/admin/reset")
    public Map<String, Object> reset() {
        chaos.set(0, 0);
        service.resetDemoData();
        return Map.of("message", "演示数据已重置");
    }

    @GetMapping("/health")
    public Map<String, Object> health() {
        return Map.of("service", "inventory-service", "status", "UP");
    }
}
