package com.example.idempotency;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

/**
 * 幂等范例（Java / Spring Boot 版）
 *
 * 对应正文：chapters/05-distributed/03-idempotency.md
 *
 * 同一个请求来两次（用户连点、网关超时重试、消息队列重复投递），结果要和来一次一样。
 * 演示四种最常用的幂等手段：
 *   1. 幂等键 + 唯一索引（OrderService#createOrder），以及「先查再插」为什么没用（createOrderNaive）
 *   2. Token 机制（TokenService）
 *   3. 状态机防重（OrderService#pay / cancel）
 *   4. 消息消费去重（PointsConsumer）
 */
@SpringBootApplication
public class IdempotencyApplication {
    public static void main(String[] args) {
        SpringApplication.run(IdempotencyApplication.class, args);
    }
}
