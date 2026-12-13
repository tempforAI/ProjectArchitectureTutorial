package com.example.order.infrastructure;

import com.example.order.domain.Customer;
import com.example.order.domain.CustomerRepository;
import com.example.order.domain.Ids.CustomerId;

import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

public class InMemoryCustomerRepository implements CustomerRepository {

    private final Map<CustomerId, Customer> store = new HashMap<>();

    public InMemoryCustomerRepository add(Customer c) {
        store.put(c.id(), c);
        return this;
    }

    @Override
    public Optional<Customer> findById(CustomerId id) {
        return Optional.ofNullable(store.get(id));
    }
}
