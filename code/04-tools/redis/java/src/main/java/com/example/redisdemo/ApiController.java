package com.example.redisdemo;

import jakarta.servlet.http.HttpServletRequest;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * 所有 HTTP 接口。接口路径、参数、返回格式和 Python 版完全一致，
 * 所以 scripts/demo.py 可以同时测试两个版本。
 */
@RestController
public class ApiController {

    private final ProductCacheService products;
    private final SlowDatabase db;
    private final RankingService ranking;
    private final SeckillService seckill;
    private final OrderPayService pay;
    private final RateLimiter rateLimiter;

    public ApiController(ProductCacheService products, SlowDatabase db, RankingService ranking,
                         SeckillService seckill, OrderPayService pay, RateLimiter rateLimiter) {
        this.products = products;
        this.db = db;
        this.ranking = ranking;
        this.seckill = seckill;
        this.pay = pay;
        this.rateLimiter = rateLimiter;
    }

    // ---------- 1. 缓存 ----------

    @GetMapping("/products/{id}")
    public Map<String, Object> getProduct(@PathVariable long id, @RequestParam(defaultValue = "true") boolean mutex) {
        long start = System.nanoTime();
        ProductCacheService.Lookup result = products.getProduct(id, mutex);
        double costMs = Math.round((System.nanoTime() - start) / 100_000.0) / 10.0;
        if (result.product().isEmpty()) {
            throw new ApiException(HttpStatus.NOT_FOUND,
                    Map.of("message", "商品不存在", "source", result.source(), "costMs", costMs));
        }
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("data", result.product().get());
        body.put("source", result.source());
        body.put("costMs", costMs);
        return body;
    }

    public record ProductUpdate(String name, double price) {}

    @PutMapping("/products/{id}")
    public Map<String, Object> updateProduct(@PathVariable long id, @RequestBody ProductUpdate body) {
        if (!products.updateProduct(id, body.name(), body.price())) {
            throw new ApiException(HttpStatus.NOT_FOUND, "商品不存在");
        }
        return Map.of("message", "已更新数据库并删除缓存，下次读取会从数据库加载最新数据");
    }

    @DeleteMapping("/products/{id}/cache")
    public Map<String, Object> evict(@PathVariable long id) {
        products.evict(id);
        return Map.of("message", "已删除 product:" + id + " 的缓存");
    }

    @GetMapping("/stats")
    public Map<String, Object> stats() {
        return Map.of("dbQueryCount", db.getQueryCount());
    }

    @PostMapping("/stats/reset")
    public Map<String, Object> resetStats() {
        db.resetQueryCount();
        return Map.of("dbQueryCount", 0);
    }

    // ---------- 2. 计数器 + 排行榜 ----------

    @PostMapping("/products/{id}/view")
    public Map<String, Object> view(@PathVariable long id) {
        return Map.of("productId", id, "views", ranking.view(id));
    }

    @GetMapping("/ranking")
    public List<Map<String, Object>> ranking(@RequestParam(defaultValue = "5") int top) {
        return ranking.top(top);
    }

    // ---------- 3. 秒杀 ----------

    @PostMapping("/seckill/{id}/init")
    public Map<String, Object> seckillInit(@PathVariable long id, @RequestParam(defaultValue = "10") int stock) {
        seckill.init(id, stock);
        return Map.of("productId", id, "stock", stock);
    }

    @PostMapping("/seckill/{id}")
    public Map<String, Object> seckill(@PathVariable long id, @RequestParam String userId) {
        long result = seckill.buy(id, userId);
        String message = result == 1 ? "抢购成功" : result == 0 ? "已售罄" : "每人限购一件，你已经买过了";
        return Map.of("result", result, "message", message, "stockLeft", seckill.stockLeft(id));
    }

    // ---------- 4. 分布式锁 ----------

    @PostMapping("/orders/{orderId}/pay")
    public Map<String, Object> pay(@PathVariable String orderId) {
        if (!pay.pay(orderId)) {
            throw new ApiException(HttpStatus.CONFLICT, "这个订单正在支付中，请勿重复提交");
        }
        return Map.of("orderId", orderId, "message", "支付成功");
    }

    // ---------- 5. 限流 ----------

    @GetMapping("/limited")
    public Map<String, Object> limited(HttpServletRequest request) {
        long count = rateLimiter.hit(request.getRemoteAddr());
        if (count > RateLimiter.LIMIT) {
            throw new ApiException(HttpStatus.TOO_MANY_REQUESTS,
                    "请求太频繁：每 " + RateLimiter.WINDOW_SECONDS + " 秒最多 " + RateLimiter.LIMIT + " 次");
        }
        return Map.of("message", "请求成功", "usedInThisWindow", count, "limit", RateLimiter.LIMIT);
    }

    /** 统一的错误格式：{"detail": ...}，和 Python 版（FastAPI）保持一致 */
    @ExceptionHandler(ApiException.class)
    public ResponseEntity<Map<String, Object>> handle(ApiException e) {
        return ResponseEntity.status(e.getStatus()).body(Map.of("detail", e.getDetail()));
    }
}
