package com.example.resilience;

import io.github.resilience4j.circuitbreaker.CallNotPermittedException;
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.circuitbreaker.CircuitBreakerRegistry;
import org.springframework.stereotype.Service;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.TimeoutException;

/**
 * 商品详情：调推荐服务时套上熔断器，失败、超时、熔断时都走兜底。
 *
 * 也可以用注解写法：在方法上加 @CircuitBreaker(name = "recommendation", fallbackMethod = "fallback")。
 * 这里用编程式 API，是为了让「先问熔断器 → 调用 → 报告结果 → 兜底」每一步都看得见。
 */
@Service
public class ProductService {
    static final List<String> FALLBACK_RECOMMENDATIONS = List.of("热销：无线鼠标", "热销：显示器支架", "热销：USB 扩展坞");

    private final RecommendationClient client;
    private final CircuitBreaker breaker;
    private volatile boolean degradeSwitch = false;     // 降级开关：打开后不调推荐服务

    public ProductService(RecommendationClient client, CircuitBreakerRegistry registry) {
        this.client = client;
        this.breaker = registry.circuitBreaker("recommendation");   // 参数来自 application.yml
    }

    public Map<String, Object> detail(long productId) {
        if (degradeSwitch) return result(productId, FALLBACK_RECOMMENDATIONS, "degraded", "降级开关已打开，不调用推荐服务");
        try {
            // executeCallable：先问熔断器能不能调；调用抛异常就记一次失败，正常返回就记一次成功
            List<String> recs = breaker.executeCallable(() -> client.recommend(productId));
            return result(productId, recs, "live", "");
        } catch (CallNotPermittedException e) {
            return result(productId, FALLBACK_RECOMMENDATIONS, "fallback", "熔断器打开，直接走兜底，不调用推荐服务");
        } catch (TimeoutException e) {
            return result(productId, FALLBACK_RECOMMENDATIONS, "fallback", "推荐服务超时，等了 500 毫秒");
        } catch (Exception e) {
            return result(productId, FALLBACK_RECOMMENDATIONS, "fallback", "推荐服务报错");
        }
    }

    private Map<String, Object> result(long productId, List<String> recs, String source, String reason) {
        var m = new LinkedHashMap<String, Object>();
        m.put("productId", productId);
        m.put("name", productId == 1 ? "机械键盘" : "未知商品");
        m.put("price", productId == 1 ? 399 : 0);
        m.put("recommendations", recs);
        m.put("source", source);
        m.put("reason", reason);
        m.put("breakerState", breaker.getState().name());
        return m;
    }

    public void setDegrade(boolean on) {
        degradeSwitch = on;
    }

    public Map<String, Object> breakerSnapshot() {
        var metrics = breaker.getMetrics();
        return Map.of("state", breaker.getState().name(),
                "bufferedCalls", metrics.getNumberOfBufferedCalls(),
                "failedCalls", metrics.getNumberOfFailedCalls());
    }

    public void reset() {
        breaker.reset();          // 回到 CLOSED，统计清零
        degradeSwitch = false;
    }
}
