package com.example.gateway;

import org.springframework.cloud.gateway.filter.ratelimit.KeyResolver;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import reactor.core.publisher.Mono;

import java.net.InetSocketAddress;

/**
 * 限流的「按什么来限」。
 *
 * Spring Cloud Gateway 内置了 RequestRateLimiter 过滤器（令牌桶算法，计数存在 Redis 里），
 * 但它不知道你想按用户限、按 IP 限、还是按接口限，需要你提供一个 KeyResolver。
 *
 * 这里的规则：登录了就按用户 id 限（每个用户一个桶），没登录就按客户端 IP 限。
 * 因为鉴权过滤器排在限流过滤器前面，走到这里时 X-User-Id 已经被网关填好了。
 */
@Configuration
public class RateLimitConfig {

    @Bean
    public KeyResolver userKeyResolver() {
        return exchange -> {
            String userId = exchange.getRequest().getHeaders().getFirst("X-User-Id");
            if (userId != null) {
                return Mono.just("user:" + userId);
            }
            InetSocketAddress addr = exchange.getRequest().getRemoteAddress();
            return Mono.just("ip:" + (addr == null ? "unknown" : addr.getAddress().getHostAddress()));
        };
    }
}
