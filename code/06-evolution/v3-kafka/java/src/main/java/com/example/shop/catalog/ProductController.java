package com.example.shop.catalog;

import java.math.BigDecimal;
import java.util.List;
import java.util.Map;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import com.example.shop.ranking.RankingService;

@RestController
public class ProductController {
    public record ProductUpdate(String name, BigDecimal price) {
    }

    private final ProductService products;
    private final RankingService ranking;

    public ProductController(ProductService products, RankingService ranking) {
        this.products = products;
        this.ranking = ranking;
    }

    @GetMapping("/products")
    public List<Product> list() {
        return products.listAll();
    }

    /** v2 新增：热销排行榜，数据在 Redis 的 Sorted Set 里 */
    @GetMapping("/products/ranking")
    public List<Map<String, Object>> ranking(@RequestParam(defaultValue = "5") int top) {
        return ranking.top(top);
    }

    @GetMapping("/products/{id}")
    public Map<String, Object> detail(@PathVariable long id, @RequestParam(defaultValue = "false") boolean nocache) {
        long start = System.nanoTime();
        Map<String, Object> body = products.detail(id, !nocache);
        body.put("costMs", (System.nanoTime() - start) / 100_000 / 10.0);
        return body;
    }

    /** v2 新增：后台改商品名称和价格，用来演示「先改数据库再删缓存」 */
    @PutMapping("/products/{id}")
    public Map<String, Object> update(@PathVariable long id, @RequestBody ProductUpdate body) {
        products.update(id, body.name(), body.price());
        return Map.of("message", "已更新数据库并删除缓存，下次读取会从数据库加载最新数据");
    }
}
