package com.example.shop.catalog;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class ProductController {
    private final ProductService products;

    public ProductController(ProductService products) {
        this.products = products;
    }

    @GetMapping("/products")
    public List<Product> list() {
        return products.listAll();
    }

    @GetMapping("/products/{id}")
    public Map<String, Object> detail(@PathVariable long id) {
        long start = System.nanoTime();
        Map<String, Object> body = new LinkedHashMap<>(products.detail(id));
        body.put("source", "db");                                   // 这次数据从哪来：v1 永远是数据库
        body.put("costMs", (System.nanoTime() - start) / 100_000 / 10.0);
        return body;
    }
}
