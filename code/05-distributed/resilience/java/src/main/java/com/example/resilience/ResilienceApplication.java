package com.example.resilience;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

/**
 * 限流、熔断、降级范例（Java / Spring Boot 版）
 *
 * 对应正文：chapters/05-distributed/05-rate-limit-circuit-breaker.md
 *
 * 场景：商品详情页 GET /products/{id}。商品信息是自己的，「猜你喜欢」要调推荐服务。
 *   - 超时：最多等 500 毫秒（RecommendationClient）
 *   - 熔断：Resilience4j CircuitBreaker，参数在 application.yml（ProductService）
 *   - 降级：兜底返回静态热销榜；还可以手动打开降级开关
 *   - 限流：秒杀接口 POST /flash-sale 用令牌桶（TokenBucket）
 */
@SpringBootApplication
public class ResilienceApplication {
    public static void main(String[] args) {
        SpringApplication.run(ResilienceApplication.class, args);
    }
}
