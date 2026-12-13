package com.example.shop.application.port.out;

/** 出站端口：库存。只管存取，「够不够」由业务核心判断 */
public interface StockRepository {
    int quantityOf(long productId);

    void save(long productId, int quantity);
}
