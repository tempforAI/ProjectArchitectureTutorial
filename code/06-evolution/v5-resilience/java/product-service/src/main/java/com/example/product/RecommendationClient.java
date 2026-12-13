package com.example.product;

import java.time.Duration;
import java.util.List;
import java.util.Map;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.circuitbreaker.CircuitBreakerRegistry;

/**
 * 调用推荐服务（v5 新增）。推荐是非核心功能，规则比库存更狠：
 * 超时只给 300 毫秒，失败、超时、熔断一律返回一份写死的「默认热门」，用户几乎感觉不到。
 */
@Component
public class RecommendationClient {
    /** 降级用的兜底数据。真实系统里一般是定时任务算好、放在本地缓存里的热门榜 */
    static final List<Long> FALLBACK = List.of(1L, 2L, 3L);

    public record Recommendation(List<Long> productIds, String source) {
    }

    private final RestClient http;
    private final CircuitBreaker breaker;

    public RecommendationClient(@Value("${shop.recommendation-url}") String baseUrl, CircuitBreakerRegistry registry) {
        SimpleClientHttpRequestFactory f = new SimpleClientHttpRequestFactory();
        f.setConnectTimeout(Duration.ofMillis(200));
        f.setReadTimeout(Duration.ofMillis(300));
        this.http = RestClient.builder().baseUrl(baseUrl).requestFactory(f).build();
        this.breaker = registry.circuitBreaker("recommendation");
    }

    public Recommendation recommend(long productId) {
        try {
            Map<?, ?> body = breaker.executeSupplier(
                    () -> http.get().uri("/recommendations/{id}", productId).retrieve().body(Map.class));
            List<Long> ids = ((List<?>) body.get("productIds")).stream().map(x -> ((Number) x).longValue()).toList();
            return new Recommendation(ids, "recommendation-service");
        } catch (Exception e) {
            return new Recommendation(FALLBACK, "fallback");     // 降级：默认热门
        }
    }

    public String state() {
        return breaker.getState().name();
    }
}
