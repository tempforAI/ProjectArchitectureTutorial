package com.example.order;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

/**
 * 订单服务：下单、支付回调，以及 v3 的三个履约消费者（积分、短信、物流）。
 * 按绞杀者模式一块一块往外拆：这一版先拆商品和库存，履约暂时还留在订单服务里，
 * 等它真的需要独立扩容或者换团队维护时，再拆成履约服务。消费者本来就是靠 Kafka 解耦的，到时候搬家很容易。
 */
@SpringBootApplication
public class OrderApplication {
    public static void main(String[] args) {
        SpringApplication.run(OrderApplication.class, args);
    }
}
