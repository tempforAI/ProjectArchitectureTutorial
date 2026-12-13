package com.example.gateway;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

/**
 * 网关的启动类。路由规则都在 application.yml 里，这个项目几乎不用写 Java 代码，
 * 这正是 Spring Cloud Gateway 的好处：大部分功能（路由、限流、重试、鉴权）靠配置就能完成。
 */
@SpringBootApplication
public class GatewayApplication {
    public static void main(String[] args) {
        SpringApplication.run(GatewayApplication.class, args);
    }
}
