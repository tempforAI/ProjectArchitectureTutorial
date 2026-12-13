package com.example.gateway;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

/**
 * API 网关：外部请求的唯一入口。前端和支付平台只知道网关的地址，不知道后面拆成了几个服务。
 * 路由规则全在 application.yml 里，这里几乎不用写代码。
 */
@SpringBootApplication
public class GatewayApplication {
    public static void main(String[] args) {
        SpringApplication.run(GatewayApplication.class, args);
    }
}
