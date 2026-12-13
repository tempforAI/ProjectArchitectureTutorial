package com.example.order.client;

import java.util.Map;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Component;
import org.springframework.web.client.HttpClientErrorException;
import org.springframework.web.client.RestClient;

import com.example.order.common.ApiException;

import io.github.resilience4j.circuitbreaker.CallNotPermittedException;
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.circuitbreaker.CircuitBreakerRegistry;

/**
 * 调库存服务扣减和释放。两个接口都以订单号做幂等，所以超时后可以放心重试。
 * v5：扣减外面包了熔断器。库存服务出问题时，下单几毫秒就失败，而不是每单都等满 2 秒超时。
 */
@Component
public class InventoryClient {
    private final RestClient http;
    private final CircuitBreaker breaker;

    public InventoryClient(@Qualifier("inventoryHttp") RestClient http, CircuitBreakerRegistry registry) {
        this.http = http;
        this.breaker = registry.circuitBreaker("inventory");
    }

    public void deduct(long orderId, long productId, int quantity) {
        try {
            breaker.executeRunnable(() -> doDeduct(orderId, productId, quantity));
        } catch (CallNotPermittedException e) {
            throw new BreakerOpenException("库存服务熔断中");
        }
    }

    private void doDeduct(long orderId, long productId, int quantity) {
        try {
            http.post().uri("/inventory/deduct").body(Map.of("orderId", orderId, "productId", productId,
                    "quantity", quantity)).retrieve().toBodilessEntity();
        } catch (HttpClientErrorException.Conflict e) {
            // 对方明确说「不行」（库存不足、订单已取消）：业务失败，不是故障，熔断器配置里忽略了它
            Map<?, ?> err = e.getResponseBodyAs(Map.class);
            throw new ApiException(HttpStatus.CONFLICT, err == null ? "库存不足" : String.valueOf(err.get("error")));
        } catch (Exception e) {
            throw new RemoteCallException("库存服务暂时不可用", e);
        }
    }

    /**
     * 补偿：把这个订单扣掉的库存还回去。补偿不走熔断器：就算熔断了也要试一次，
     * 失败了只能记日志、交给对账任务，所以这里不往外抛。
     */
    public String release(long orderId, long productId, int quantity) {
        try {
            Map<?, ?> b = http.post().uri("/inventory/release").body(Map.of("orderId", orderId,
                    "productId", productId, "quantity", quantity)).retrieve().body(Map.class);
            return b == null ? "UNKNOWN" : String.valueOf(b.get("result"));
        } catch (Exception e) {
            return "FAILED（需要对账任务兜底）";
        }
    }

    /** 秒杀开始前，从库存服务读一次库存，放进 Redis */
    public int stockOf(long productId) {
        try {
            Map<?, ?> b = http.get().uri("/inventory/{id}", productId).retrieve().body(Map.class);
            return ((Number) b.get("stock")).intValue();
        } catch (Exception e) {
            throw new RemoteCallException("库存服务暂时不可用", e);
        }
    }

    public String state() {
        return breaker.getState().name();
    }
}
