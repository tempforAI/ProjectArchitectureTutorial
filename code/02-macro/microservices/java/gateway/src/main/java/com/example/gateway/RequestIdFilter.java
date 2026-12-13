package com.example.gateway;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.cloud.gateway.filter.GatewayFilterChain;
import org.springframework.cloud.gateway.filter.GlobalFilter;
import org.springframework.core.Ordered;
import org.springframework.http.server.reactive.ServerHttpRequest;
import org.springframework.stereotype.Component;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

import java.util.UUID;

/**
 * 全局过滤器：给每个进来的请求编一个号（X-Request-Id），一路传给后面的服务。
 * 一个请求要经过好几个服务，出了问题时，靠这个编号把散落在各个服务里的日志串起来。
 * 生产环境会用 OpenTelemetry、SkyWalking 这类链路追踪工具自动完成这件事。
 */
@Component
public class RequestIdFilter implements GlobalFilter, Ordered {
    private static final Logger log = LoggerFactory.getLogger(RequestIdFilter.class);

    @Override
    public Mono<Void> filter(ServerWebExchange exchange, GatewayFilterChain chain) {
        String id = exchange.getRequest().getHeaders().getFirst("X-Request-Id");
        if (id == null || id.isBlank()) {
            id = UUID.randomUUID().toString().substring(0, 8);
        }
        final String requestId = id;
        ServerHttpRequest req = exchange.getRequest().mutate().header("X-Request-Id", requestId).build();
        long start = System.currentTimeMillis();
        log.info("[{}] → {} {}", requestId, req.getMethod(), req.getURI().getPath());
        exchange.getResponse().getHeaders().add("X-Request-Id", requestId);   // 也告诉调用方，方便报障
        return chain.filter(exchange.mutate().request(req).build())
                .doFinally(s -> log.info("[{}] ← {} 耗时 {} ms", requestId,
                        exchange.getResponse().getStatusCode(), System.currentTimeMillis() - start));
    }

    @Override
    public int getOrder() {
        return -1;   // 尽量早执行
    }
}
