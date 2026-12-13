package com.example.registry;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.EnableConfigurationProperties;

/**
 * 注册中心与配置中心范例（Spring Cloud Consul 版）：库存服务 inventory-service。
 *
 * 对应正文：chapters/04-tools/08-nacos-consul.md
 *
 * 这个程序同时扮演两个角色：
 *   1. 服务提供者：启动时把自己注册到 Consul，提供 /stock/{sku} 查询库存。
 *      Consul 每 5 秒访问一次 /actuator/health，不健康的实例会被摘掉。
 *   2. 服务调用者：/call/stock/{sku} 用「服务名」调用库存服务，
 *      由注册中心告诉它当前有哪些健康实例，再轮询挑一个。
 *      （真实项目里调用者通常是订单服务，这里为了少写一个程序合在了一起。）
 *
 * 配置 inventory.* 来自 Consul KV（config/inventory-service/data），改了之后几秒内自动生效，不用重启。
 */
@SpringBootApplication
@EnableConfigurationProperties(InventoryProperties.class)
public class InventoryApplication {
    public static void main(String[] args) {
        SpringApplication.run(InventoryApplication.class, args);
    }
}
