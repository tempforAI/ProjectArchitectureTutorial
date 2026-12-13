package com.example.order.domain;

import com.example.order.domain.Ids.CustomerId;

import java.util.Optional;

public interface CustomerRepository {
    Optional<Customer> findById(CustomerId id);
}
