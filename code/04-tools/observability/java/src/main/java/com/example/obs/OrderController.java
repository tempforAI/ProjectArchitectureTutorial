package com.example.obs;

import io.micrometer.tracing.Tracer;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.util.LinkedHashMap;
import java.util.Map;

@RestController
public class OrderController {

    private final OrderService orders;
    private final Chaos chaos;
    private final Tracer tracer;

    public OrderController(OrderService orders, Chaos chaos, Tracer tracer) {
        this.orders = orders;
        this.chaos = chaos;
        this.tracer = tracer;
    }

    public record CreateOrder(String sku, int qty, String userId) {
    }

    @PostMapping("/api/orders")
    public ResponseEntity<Map<String, Object>> create(@RequestBody CreateOrder req) {
        Map<String, Object> body = new LinkedHashMap<>();
        try {
            body.putAll(orders.create(req.sku(), req.qty(), req.userId()));
            body.put("trace_id", traceId());
            return ResponseEntity.ok(body);
        } catch (OrderService.OrderException e) {
            body.put("error", e.getMessage());
            // 把 traceId 返回给调用方：用户反馈「下单失败」时，客服拿着这个 id 就能查到完整的日志和链路
            body.put("trace_id", traceId());
            return ResponseEntity.status(e.status).body(body);
        }
    }

    /** 故障注入：POST /admin/chaos?errorRate=0.3&slowMs=800 */
    @PostMapping("/admin/chaos")
    public Map<String, Object> chaos(@RequestParam(defaultValue = "0") double errorRate,
                                     @RequestParam(defaultValue = "0") long slowMs) {
        chaos.set(errorRate, slowMs);
        return Map.of("error_rate", chaos.errorRate(), "slow_ms", chaos.slowMs());
    }

    private String traceId() {
        var span = tracer.currentSpan();
        return span == null ? "" : span.context().traceId();
    }
}
