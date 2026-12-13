package com.example.resilience;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import java.util.Map;
import java.util.Set;

/** 所有 HTTP 接口，路径和字段与 Python 版完全一样 */
@RestController
public class ApiController {
    private final ProductService products;
    private final RecommendationClient client;
    private final TokenBucket flashSaleBucket = new TokenBucket(5, 1);   // 秒杀：最多攒 5 个令牌，每秒补 1 个

    public ApiController(ProductService products, RecommendationClient client) {
        this.products = products;
        this.client = client;
    }

    @GetMapping("/products/{id}")
    public Map<String, Object> detail(@PathVariable long id) {
        return products.detail(id);
    }

    @PostMapping("/flash-sale")
    public ResponseEntity<?> flashSale() {
        if (!flashSaleBucket.tryAcquire()) {
            return ResponseEntity.status(429).body(Map.of("message", "人太多了，请稍后再试"));
        }
        return ResponseEntity.ok(Map.of("message", "抢购成功"));
    }

    @PostMapping("/admin/downstream")
    public ResponseEntity<?> downstream(@RequestParam String mode) {
        if (!Set.of("ok", "slow", "fail").contains(mode)) {
            return ResponseEntity.badRequest().body(Map.of("message", "mode 只能是 ok / slow / fail"));
        }
        client.setMode(mode);
        return ResponseEntity.ok(Map.of("downstreamMode", mode));
    }

    @PostMapping("/admin/degrade")
    public Map<String, Object> degrade(@RequestParam boolean on) {
        products.setDegrade(on);
        return Map.of("degrade", on);
    }

    @GetMapping("/admin/breaker")
    public Map<String, Object> breaker() {
        return products.breakerSnapshot();
    }

    @PostMapping("/admin/reset")
    public Map<String, Object> reset() {
        products.reset();
        flashSaleBucket.reset();
        client.setMode("ok");
        return Map.of("message", "已重置");
    }
}
