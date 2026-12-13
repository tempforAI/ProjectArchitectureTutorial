package com.example.product;

import java.time.Duration;
import java.util.Map;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

import io.github.resilience4j.circuitbreaker.CallNotPermittedException;
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.circuitbreaker.CircuitBreakerRegistry;

/**
 * 调用库存服务。v4 只有超时；v5 在超时外面再包一层熔断器。
 *
 * 只有超时的问题：库存服务变慢时，每个商品详情请求都要白等 800 毫秒才失败，
 * 大促时几千个请求一起白等，商品服务的线程全被占住，自己也被拖垮了（这就是雪崩）。
 * 熔断器发现「最近一半都失败了」，就干脆不再去调，直接返回降级结果，几毫秒就结束。
 */
@Component
public class InventoryClient {
    public record StockResult(Integer stock, String error) {
    }

    private final RestClient http;
    private final CircuitBreaker breaker;

    public InventoryClient(@Value("${shop.inventory-url}") String baseUrl, CircuitBreakerRegistry registry) {
        SimpleClientHttpRequestFactory f = new SimpleClientHttpRequestFactory();
        f.setConnectTimeout(Duration.ofMillis(300));
        f.setReadTimeout(Duration.ofMillis(800));
        this.http = RestClient.builder().baseUrl(baseUrl).requestFactory(f).build();
        this.breaker = registry.circuitBreaker("inventory");
    }

    public StockResult stockOf(long productId) {
        try {
            Map<?, ?> body = breaker.executeSupplier(
                    () -> http.get().uri("/inventory/{id}", productId).retrieve().body(Map.class));
            return new StockResult(((Number) body.get("stock")).intValue(), null);
        } catch (CallNotPermittedException e) {
            return new StockResult(null, "库存服务熔断中，直接降级");          // 根本没发请求
        } catch (Exception e) {
            return new StockResult(null, "库存服务暂时不可用");
        }
    }

    public String state() {
        return breaker.getState().name();
    }
}
