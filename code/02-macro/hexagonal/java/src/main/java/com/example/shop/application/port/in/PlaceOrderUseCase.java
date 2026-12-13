package com.example.shop.application.port.in;

import com.example.shop.domain.Order;

import java.util.List;

/**
 * 入站端口（Driving Port）：系统「能做什么」。
 * Web 控制器、命令行、定时任务、测试，都是通过这个接口来驱动业务核心的。
 */
public interface PlaceOrderUseCase {
    record Item(long productId, int quantity) {}

    Order placeOrder(String userId, List<Item> items);
}
