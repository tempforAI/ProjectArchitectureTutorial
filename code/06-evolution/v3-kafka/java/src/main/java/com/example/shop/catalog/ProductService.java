package com.example.shop.catalog;

import java.math.BigDecimal;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;

import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;

import com.example.shop.common.ApiException;
import com.example.shop.inventory.RedisStockService;

@Service
public class ProductService {
    private final ProductRepository repo;
    private final ProductCacheService cache;
    private final RedisStockService stock;

    public ProductService(ProductRepository repo, ProductCacheService cache, RedisStockService stock) {
        this.repo = repo;
        this.cache = cache;
        this.stock = stock;
    }

    public List<Product> listAll() {
        return repo.listAll();
    }

    public Optional<Product> find(long id) {
        return repo.find(id);
    }

    /** 商品详情 = 缓存里的商品信息 + Redis 里的实时库存。v1 这里每次都查数据库 */
    public Map<String, Object> detail(long id, boolean useCache) {
        ProductCacheService.Lookup r = cache.get(id, useCache);
        if (r.product() == null) {
            throw new ApiException(HttpStatus.NOT_FOUND, "商品不存在");
        }
        Product p = r.product();
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("id", p.id());
        body.put("name", p.name());
        body.put("price", p.price());
        body.put("description", p.description());
        body.put("stock", stock.stockOf(id));
        body.put("source", r.source());
        return body;
    }

    /** 改商品：先改数据库，再删缓存（为什么是这个顺序，见第 4 章 4.1.5 节） */
    public void update(long id, String name, BigDecimal price) {
        if (!repo.update(id, name, price)) {
            throw new ApiException(HttpStatus.NOT_FOUND, "商品不存在");
        }
        cache.evict(id);
    }
}
