package com.example.order.client;

import java.time.Duration;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

/**
 * 两个 HTTP 客户端。每次远程调用都要有超时：连接 300 毫秒，读 2 秒。
 * 不设超时，对方一卡住，我们的线程就全被拖住，最后一起挂（6.5 节会专门讲）。
 */
@Configuration
public class Clients {
    private static RestClient build(String baseUrl) {
        SimpleClientHttpRequestFactory f = new SimpleClientHttpRequestFactory();
        f.setConnectTimeout(Duration.ofMillis(300));
        f.setReadTimeout(Duration.ofSeconds(2));
        return RestClient.builder().baseUrl(baseUrl).requestFactory(f).build();
    }

    @Bean
    public RestClient productHttp(@Value("${shop.product-url}") String url) {
        return build(url);
    }

    @Bean
    public RestClient inventoryHttp(@Value("${shop.inventory-url}") String url) {
        return build(url);
    }
}
