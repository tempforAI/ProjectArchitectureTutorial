package com.example.shop.application.port.in;

import com.example.shop.domain.Order;

import java.util.List;

/** 入站端口：只读查询 */
public interface ShopQueries {
    record ProductStock(long id, String name, int price, int stock) {}

    List<ProductStock> listProducts();

    Order getOrder(long id);
}
