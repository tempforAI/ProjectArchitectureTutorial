package com.example.gateway;

import java.util.UUID;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.cloud.gateway.filter.GatewayFilterChain;
import org.springframework.cloud.gateway.filter.GlobalFilter;
import org.springframework.cloud.gateway.route.Route;
import org.springframework.cloud.gateway.support.ServerWebExchangeUtils;
import org.springframework.core.Ordered;
import org.springframework.http.server.reactive.ServerHttpRequest;
import org.springframework.stereotype.Component;
import org.springframework.web.server.ServerWebExchange;

import reactor.core.publisher.Mono;

/**
 * 全局过滤器：给每个请求一个 X-Request-Id，转发给后面的服务，并且原样返回给调用方。
 * 一个请求经过网关、订单服务、商品服务、库存服务，日志里都带着同一个 id，排查问题时才串得起来。
 * 顺便打一行访问日志：哪个路由、哪个服务、状态码、耗时。
 */
@Component
public class RequestIdFilter implements GlobalFilter, Ordered {
    private static final Logger log = LoggerFactory.getLogger("gateway");

    @Override
    public Mono<Void> filter(ServerWebExchange exchange, GatewayFilterChain chain) {
        String id = exchange.getRequest().getHeaders().getFirst("X-Request-Id");
        String requestId = id != null ? id : UUID.randomUUID().toString().substring(0, 8);
        ServerHttpRequest req = exchange.getRequest().mutate().header("X-Request-Id", requestId).build();
        exchange.getResponse().getHeaders().set("X-Request-Id", requestId);
        long start = System.nanoTime();
        return chain.filter(exchange.mutate().request(req).build()).doFinally(s -> {
            Route route = exchange.getAttribute(ServerWebExchangeUtils.GATEWAY_ROUTE_ATTR);
            log.info("[{}] {} {} -> {} {} {}ms", requestId, req.getMethod(), req.getURI().getRawPath(),
                    route == null ? "-" : route.getId(), exchange.getResponse().getStatusCode(),
                    (System.nanoTime() - start) / 1_000_000);
        });
    }

    @Override
    public int getOrder() {
        return Ordered.HIGHEST_PRECEDENCE;
    }
}
