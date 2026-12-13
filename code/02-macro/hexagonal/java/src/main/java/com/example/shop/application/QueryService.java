package com.example.shop.application;

import com.example.shop.application.port.in.ShopQueries;
import com.example.shop.application.port.out.OrderRepository;
import com.example.shop.application.port.out.ProductRepository;
import com.example.shop.application.port.out.StockRepository;
import com.example.shop.domain.DomainException;
import com.example.shop.domain.Order;

import java.util.List;

public class QueryService implements ShopQueries {
    private final ProductRepository products;
    private final StockRepository stock;
    private final OrderRepository orders;

    public QueryService(ProductRepository products, StockRepository stock, OrderRepository orders) {
        this.products = products;
        this.stock = stock;
        this.orders = orders;
    }

    @Override
    public List<ProductStock> listProducts() {
        return products.findAll().stream()
                .map(p -> new ProductStock(p.id(), p.name(), p.price(), stock.quantityOf(p.id())))
                .toList();
    }

    @Override
    public Order getOrder(long id) {
        return orders.findById(id).orElseThrow(() ->
                new DomainException(DomainException.Kind.NOT_FOUND, "订单不存在：" + id));
    }
}
