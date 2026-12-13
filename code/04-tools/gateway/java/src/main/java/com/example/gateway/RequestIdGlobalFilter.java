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
 * 全局过滤器：对「所有路由」都生效，不用在配置里一条条写。
 *
 * 做两件事：
 *   1. 请求编号：客户端没带 X-Request-Id 就生成一个，传给后端，也写进响应头。
 *      出了问题，用户把这个编号报给你，你就能在网关和后端的日志里找到同一个请求。
 *      （这是「链路追踪」最朴素的形式，4.10 节会讲 OpenTelemetry 怎么把它做完整。）
 *   2. 访问日志：记录方法、路径、状态码、耗时。
 *
 * getOrder() 返回值越小越先执行。这里设成很靠前，保证后面的鉴权、限流过滤器都能拿到请求编号。
 */
@Component
public class RequestIdGlobalFilter implements GlobalFilter, Ordered {

    private static final Logger log = LoggerFactory.getLogger("access");

    @Override
    public Mono<Void> filter(ServerWebExchange exchange, GatewayFilterChain chain) {
        long start = System.currentTimeMillis();
        String incoming = exchange.getRequest().getHeaders().getFirst("X-Request-Id");
        String requestId = incoming != null ? incoming : UUID.randomUUID().toString().substring(0, 8);

        ServerHttpRequest req = exchange.getRequest().mutate()
                .headers(h -> h.set("X-Request-Id", requestId))
                .build();
        exchange.getResponse().getHeaders().set("X-Request-Id", requestId);
        exchange.getResponse().getHeaders().set("X-Gateway", "spring-cloud-gateway");

        return chain.filter(exchange.mutate().request(req).build())
                .doFinally(signal -> log.info("{} {} {} -> {} ({} ms)",
                        requestId,
                        req.getMethod(),
                        req.getURI().getPath(),
                        exchange.getResponse().getStatusCode(),
                        System.currentTimeMillis() - start));
    }

    @Override
    public int getOrder() {
        return Ordered.HIGHEST_PRECEDENCE + 100;
    }
}
