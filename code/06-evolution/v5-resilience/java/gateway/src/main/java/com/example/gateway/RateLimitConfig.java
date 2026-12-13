package com.example.gateway;

import org.springframework.cloud.gateway.filter.ratelimit.KeyResolver;
import org.springframework.cloud.gateway.route.Route;
import org.springframework.cloud.gateway.support.ServerWebExchangeUtils;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import reactor.core.publisher.Mono;

/**
 * v5 新增：限流按什么分桶。
 *
 * 这里按「路由」分：整个下单接口共用一个桶，保护的是后面的订单服务和库存服务，不管请求是谁发的。
 * 真实系统里通常再叠一层按用户或按 IP 的桶（比如每个用户每秒最多 5 次），防止一个人刷接口占光名额：
 * 把下面的 route.getId() 换成 exchange.getRequest().getHeaders().getFirst("X-User-Id") 就行。
 */
@Configuration
public class RateLimitConfig {
    @Bean
    public KeyResolver routeKeyResolver() {
        return exchange -> {
            Route route = exchange.getAttribute(ServerWebExchangeUtils.GATEWAY_ROUTE_ATTR);
            return Mono.just(route == null ? "unknown" : route.getId());
        };
    }
}
