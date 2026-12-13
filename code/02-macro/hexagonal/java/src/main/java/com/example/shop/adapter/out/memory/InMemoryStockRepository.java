package com.example.shop.adapter.out.memory;

import com.example.shop.application.port.out.StockRepository;

/** 出站适配器：库存存在内存 Map 里 */
public class InMemoryStockRepository implements StockRepository {
    private final InMemoryDatabase db;

    public InMemoryStockRepository(InMemoryDatabase db) {
        this.db = db;
    }

    @Override
    public int quantityOf(long productId) {
        synchronized (db) {
            return db.stock.getOrDefault(productId, 0);
        }
    }

    @Override
    public void save(long productId, int quantity) {
        synchronized (db) {
            db.stock.put(productId, quantity);
        }
    }
}
