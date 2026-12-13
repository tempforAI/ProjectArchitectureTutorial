package com.example.product;

import java.time.Duration;
import java.util.Map;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

/**
 * 调用库存服务。v1 到 v3 里这是一次方法调用，现在是一次 HTTP 请求：
 * 会慢、会超时、对方会挂。所以第一件事就是设超时，绝不能无限等。
 */
@Component
public class InventoryClient {
    private final RestClient http;

    public InventoryClient(@Value("${shop.inventory-url}") String baseUrl) {
        SimpleClientHttpRequestFactory f = new SimpleClientHttpRequestFactory();
        f.setConnectTimeout(Duration.ofMillis(300));
        f.setReadTimeout(Duration.ofMillis(800));
        this.http = RestClient.builder().baseUrl(baseUrl).requestFactory(f).build();
    }

    /** 查库存；库存服务不可用时返回 null，由调用方决定怎么降级 */
    public Integer stockOf(long productId) {
        try {
            Map<?, ?> body = http.get().uri("/inventory/{id}", productId).retrieve().body(Map.class);
            return body == null ? null : ((Number) body.get("stock")).intValue();
        } catch (Exception e) {
            return null;
        }
    }
}
