package com.example.soa;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

/**
 * 2.5 SOA 与 ESB（Java 版）。一个 jar，用 ROLE 环境变量启动成三个独立的进程：
 *   ROLE=erp    库存系统（老 ERP），只会说 XML，端口 8082
 *   ROLE=bus    企业服务总线，路由 + JSON⇄XML 转换 + 统一日志 + 限流，端口 8080
 *   ROLE=order  订单系统，说 JSON，所有对外调用都经过总线，端口 8081
 * 用一个 jar 只是为了方便演示；真实世界里它们是不同团队、不同年代、不同技术做的系统。
 */
@SpringBootApplication
public class SoaApplication {
    public static void main(String[] args) {
        SpringApplication.run(SoaApplication.class, args);
    }
}
