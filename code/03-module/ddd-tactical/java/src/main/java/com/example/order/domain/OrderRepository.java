package com.example.order.domain;

import com.example.order.domain.Ids.OrderId;

import java.util.Optional;

/**
 * 仓储（Repository）接口：定义在领域层，用业务语言描述「存」和「取」。
 *
 * 注意它的粒度：一次存取一整个聚合（Order 连同它的所有 OrderLine），而不是单独存 OrderLine。
 * 具体用 MySQL、MongoDB 还是内存，是基础设施层的事（见 InMemoryOrderRepository），领域层不关心。
 */
public interface OrderRepository {

    void save(Order order);

    Optional<Order> findById(OrderId id);
}
