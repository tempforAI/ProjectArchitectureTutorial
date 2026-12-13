package com.example.layers.domain;

import java.util.Optional;

public interface OrderRepository {
    void save(Order order);

    Optional<Order> findById(long id);
}
