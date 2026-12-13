package com.example.registry;

import org.springframework.cloud.client.loadbalancer.LoadBalanced;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.client.RestClient;

@Configuration
public class AppConfig {

    /**
     * 加了 @LoadBalanced 的 RestClient：URL 里可以直接写服务名，比如 http://inventory-service/stock/1。
     * 发请求前，Spring Cloud LoadBalancer 会去注册中心查 inventory-service 有哪些健康实例，轮询挑一个，
     * 再把服务名替换成真实的「IP:端口」。调用方从此不用关心对方部署在哪里、有几台。
     */
    @Bean
    @LoadBalanced
    public RestClient.Builder loadBalancedRestClientBuilder() {
        return RestClient.builder();
    }
}
