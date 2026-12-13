package com.example.shop.adapter.out.memory;

import com.example.shop.application.port.out.ProductRepository;
import com.example.shop.domain.Product;

import java.util.ArrayList;
import java.util.List;
import java.util.Optional;

/** 出站适配器：把「商品仓储」端口接到内存 Map 上 */
public class InMemoryProductRepository implements ProductRepository {
    private final InMemoryDatabase db;

    public InMemoryProductRepository(InMemoryDatabase db) {
        this.db = db;
    }

    @Override
    public Optional<Product> findById(long id) {
        synchronized (db) {
            return Optional.ofNullable(db.products.get(id));
        }
    }

    @Override
    public List<Product> findAll() {
        synchronized (db) {
            return new ArrayList<>(db.products.values());
        }
    }
}
