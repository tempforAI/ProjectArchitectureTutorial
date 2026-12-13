package com.example.layered.service;

import com.example.layered.domain.Product;
import com.example.layered.repository.ProductRepository;
import com.example.layered.repository.StockRepository;
import org.springframework.stereotype.Service;

import java.util.List;
import java.util.Map;

/**
 * 商品业务。查商品列表几乎没有业务规则，这一层只是「原样转交」：
 * 这就是分层架构常被吐槽的「污水池（sinkhole）」现象，正文 2.2.6 节会讲怎么看待它。
 */
@Service
public class ProductService {
    private final ProductRepository products;
    private final StockRepository stock;

    public ProductService(ProductRepository products, StockRepository stock) {
        this.products = products;
        this.stock = stock;
    }

    public List<Map<String, Object>> listWithStock() {
        return products.findAll().stream()
                .map(p -> Map.<String, Object>of("id", p.id(), "name", p.name(), "price", p.price(),
                        "stock", stock.findQuantity(p.id())))
                .toList();
    }

    public List<Product> findAll() {
        return products.findAll();
    }
}
