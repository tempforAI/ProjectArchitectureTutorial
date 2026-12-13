package com.example.recommendation;

import java.util.List;
import java.util.Map;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

/**
 * 推荐服务（v5 新增）：商品详情页下面那一栏「买了这个的人还买了」。
 * 它是一个典型的「非核心依赖」：挂了顶多少一栏推荐，绝不能拖慢商品详情，更不能拖垮下单。
 * 真实的推荐服务背后是模型和特征库，经常很慢；这里用一张写死的表代替，重点在上游怎么防着它。
 */
@SpringBootApplication
@RestController
public class RecommendationApplication {
    private static final Map<Long, List<Long>> RELATED = Map.of(
            1L, List.of(2L, 4L), 2L, List.of(1L, 3L), 3L, List.of(4L, 1L),
            4L, List.of(3L, 2L), 5L, List.of(6L, 2L), 6L, List.of(5L, 1L));

    private final AtomicInteger latencyMs = new AtomicInteger(0);
    private final AtomicBoolean fail = new AtomicBoolean(false);

    public static void main(String[] args) {
        SpringApplication.run(RecommendationApplication.class, args);
    }

    @GetMapping("/recommendations/{productId}")
    public ResponseEntity<Map<String, Object>> recommend(@PathVariable long productId) throws InterruptedException {
        if (latencyMs.get() > 0) {
            Thread.sleep(latencyMs.get());      // 模拟模型推理变慢
        }
        if (fail.get()) {
            return ResponseEntity.status(HttpStatus.INTERNAL_SERVER_ERROR).body(Map.of("error", "模拟故障：推荐服务出错"));
        }
        return ResponseEntity.ok(Map.of("productId", productId,
                "productIds", RELATED.getOrDefault(productId, List.of()), "servedBy", "recommendation-service"));
    }

    /** 故障注入：只为演示，生产环境不要留这种接口 */
    @PostMapping("/chaos")
    public Map<String, Object> chaos(@RequestParam(defaultValue = "0") int latencyMs,
                                     @RequestParam(defaultValue = "false") boolean fail) {
        this.latencyMs.set(latencyMs);
        this.fail.set(fail);
        return Map.of("latencyMs", latencyMs, "fail", fail);
    }
}
