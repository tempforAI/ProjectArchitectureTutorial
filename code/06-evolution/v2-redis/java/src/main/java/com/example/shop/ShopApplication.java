package com.example.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

/**
 * 电商下单系统 v1：一个单体应用 + 一个数据库。
 *
 * 所有功能（商品、库存、下单、支付回调、积分、通知、物流）都在这一个进程里，
 * 按业务分成几个包（catalog、inventory、order、payment、fulfillment），
 * 包和包之间只调用对方的 Service，不直接改对方的表。这就是「模块化单体」。
 */
@SpringBootApplication
public class ShopApplication {
    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
