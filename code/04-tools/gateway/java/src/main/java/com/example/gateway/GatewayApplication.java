package com.example.gateway;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

/**
 * API 网关范例（Spring Cloud Gateway 版）。
 *
 * 对应正文：chapters/04-tools/07-nginx-gateway.md
 *
 * 路由规则几乎全写在 application.yml 里（这就是 Spring Cloud Gateway 的常见用法：配置为主，代码为辅）。
 * Java 代码只写了三样「配置写不出来」的东西：
 *   1. AuthGatewayFilterFactory：自定义的鉴权过滤器：校验 token，把「是谁」告诉后端
 *   2. RequestIdGlobalFilter   ：全局过滤器：给每个请求编号、记录耗时
 *   3. RateLimitConfig         ：告诉内置限流器「按什么来限」（按用户，没登录就按 IP）
 */
@SpringBootApplication
public class GatewayApplication {
    public static void main(String[] args) {
        SpringApplication.run(GatewayApplication.class, args);
    }
}
