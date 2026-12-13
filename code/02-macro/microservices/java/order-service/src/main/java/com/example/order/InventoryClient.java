package com.example.order;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.http.HttpStatusCode;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;
import org.springframework.web.client.RestClientResponseException;

import java.util.Map;

/**
 * 调用库存服务的「客户端」。在单体里，这只是一次普通的方法调用；拆成微服务后，它变成了一次网络请求，
 * 于是多出了单体里不存在的三种结果：对方说「不行」、对方没回应（超时）、对方出错。
 *
 * 真实项目里常用 OpenFeign（Spring Cloud OpenFeign）写成一个接口，再配上 Nacos 做服务发现、
 * Sentinel 或 Resilience4j 做熔断。这里故意用最朴素的 RestClient，让你看清楚每一步。
 */
@Component
public class InventoryClient {

    /** 对方明确拒绝（比如库存不足）：这是业务结果，不是故障 */
    public static class Rejected extends RuntimeException {
        public Rejected(String msg) { super(msg); }
    }

    /** 对方不可用（超时、连不上、5xx）：这是分布式系统特有的故障 */
    public static class Unavailable extends RuntimeException {
        public Unavailable(String msg) { super(msg); }
    }

    private final RestClient http;

    public InventoryClient(@Value("${inventory.base-url}") String baseUrl,
                           @Value("${inventory.timeout-ms}") int timeoutMs) {
        // 一定要设超时！不设超时，库存服务一卡住，订单服务的线程会全部卡在这里等，最后自己也挂掉（雪崩）
        SimpleClientHttpRequestFactory factory = new SimpleClientHttpRequestFactory();
        factory.setConnectTimeout(timeoutMs);
        factory.setReadTimeout(timeoutMs);
        this.http = RestClient.builder().baseUrl(baseUrl).requestFactory(factory).build();
    }

    @SuppressWarnings("unchecked")
    public Map<String, Object> reserve(String requestId, String orderRef, long productId, int quantity) {
        return call(() -> http.post().uri("/inventory/reserve")
                .header("X-Request-Id", requestId)
                .body(Map.of("orderRef", orderRef, "productId", productId, "quantity", quantity))
                .retrieve()
                .body(Map.class));
    }

    @SuppressWarnings("unchecked")
    public Map<String, Object> release(String requestId, String orderRef) {
        return call(() -> http.post().uri("/inventory/release")
                .header("X-Request-Id", requestId)
                .body(Map.of("orderRef", orderRef))
                .retrieve()
                .body(Map.class));
    }

    /** 把各种网络结果翻译成两类：业务拒绝（Rejected）和服务不可用（Unavailable） */
    private Map<String, Object> call(java.util.function.Supplier<Map<String, Object>> request) {
        try {
            return request.get();
        } catch (RestClientResponseException e) {
            HttpStatusCode code = e.getStatusCode();
            if (code.is4xxClientError()) {
                Object detail = e.getResponseBodyAs(Map.class) instanceof Map<?, ?> m ? m.get("detail") : null;
                throw new Rejected(detail != null ? detail.toString() : "库存服务拒绝了请求");
            }
            throw new Unavailable("库存服务出错：HTTP " + code.value());
        } catch (RestClientException e) {
            // 连不上、读超时都会走到这里。注意：超时只代表「不知道结果」，不代表「对方没做」（见正文 2.6.6）
            throw new Unavailable("库存服务没有响应：" + e.getMostSpecificCause().getClass().getSimpleName());
        }
    }

    static HttpStatus statusOf(RuntimeException e) {
        return e instanceof Rejected ? HttpStatus.CONFLICT : HttpStatus.SERVICE_UNAVAILABLE;
    }
}
