package com.example.shop.application.port.out;

import com.example.shop.domain.Order;

import java.util.Optional;

/** 出站端口：订单 */
public interface OrderRepository {
    /** 保存新订单，返回带 id 的订单 */
    Order save(Order order);

    Optional<Order> findById(long id);
}
