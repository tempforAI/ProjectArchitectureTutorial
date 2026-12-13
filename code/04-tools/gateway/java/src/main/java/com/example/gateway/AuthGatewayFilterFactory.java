package com.example.gateway;

import org.springframework.cloud.gateway.filter.GatewayFilter;
import org.springframework.cloud.gateway.filter.factory.AbstractGatewayFilterFactory;
import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.server.reactive.ServerHttpRequest;
import org.springframework.http.server.reactive.ServerHttpResponse;
import org.springframework.stereotype.Component;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

import java.nio.charset.StandardCharsets;

/**
 * 自定义鉴权过滤器。在 application.yml 的路由里写一行 「- Auth」 就能用上。
 *
 * 命名规则：类名叫 XxxGatewayFilterFactory，配置里就写 Xxx。
 *
 * 它做三件事（这就是网关「统一鉴权」的全部套路）：
 *   1. 从 Authorization 请求头里取出 token，校验它；不合法直接返回 401，请求根本到不了后端。
 *   2. 校验通过后，把用户 id 放进 X-User-Id 请求头，后端服务直接信任它，不用自己再校验。
 *   3. 去掉 Authorization 头，后端拿不到原始 token，减少泄露的机会。
 *
 * 另外，客户端自己伪造的 X-User-Id 会被覆盖掉，所以后端可以放心使用这个头
 * （前提是后端服务只能被网关访问，不能被外网直接访问）。
 */
@Component
public class AuthGatewayFilterFactory extends AbstractGatewayFilterFactory<Object> {

    public AuthGatewayFilterFactory() {
        super(Object.class);
    }

    @Override
    public GatewayFilter apply(Object config) {
        return (exchange, chain) -> {
            String header = exchange.getRequest().getHeaders().getFirst(HttpHeaders.AUTHORIZATION);
            String token = (header != null && header.startsWith("Bearer ")) ? header.substring(7) : null;
            String userId = token == null ? null : DemoTokens.TOKEN_TO_USER.get(token);
            if (userId == null) {
                // 短路：不调用 chain.filter(...)，请求到此为止
                return reject(exchange, "未登录或 token 无效，请在请求头带上 Authorization: Bearer <token>");
            }
            ServerHttpRequest mutated = exchange.getRequest().mutate()
                    .headers(h -> {
                        h.remove(HttpHeaders.AUTHORIZATION);   // 后端不需要原始 token
                        h.set("X-User-Id", userId);            // 覆盖客户端可能伪造的值
                    })
                    .build();
            return chain.filter(exchange.mutate().request(mutated).build());
        };
    }

    private Mono<Void> reject(ServerWebExchange exchange, String message) {
        ServerHttpResponse resp = exchange.getResponse();
        resp.setStatusCode(HttpStatus.UNAUTHORIZED);
        resp.getHeaders().setContentType(MediaType.APPLICATION_JSON);
        byte[] body = ("{\"error\":\"unauthorized\",\"message\":\"" + message + "\"}")
                .getBytes(StandardCharsets.UTF_8);
        DataBuffer buf = resp.bufferFactory().wrap(body);
        return resp.writeWith(Mono.just(buf));
    }
}
