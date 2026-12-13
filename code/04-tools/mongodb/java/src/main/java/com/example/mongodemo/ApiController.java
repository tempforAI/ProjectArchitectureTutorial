package com.example.mongodemo;

import org.bson.Document;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import java.util.List;
import java.util.Map;

/**
 * 接口和 Python 版一一对应。
 * 1. POST /setup                      建集合、建索引、加校验规则，写入商品和评论
 * 2. GET  /products/{id}              一次查询拿到完整的商品详情
 * 3. GET  /search?category=&attr=&max_price=   按任意属性筛选，看执行计划
 * 4. POST /products/{id}/reviews      发表评论：事务里写评论 + 更新评分汇总（fail=true 演示回滚）
 * 5. GET  /products/{id}/reviews      评论分页
 * 6. GET  /stats/stars/{id}           聚合：各星级评论数
 * 7. GET  /stats/categories           聚合：每个品类的商品数、价格区间、总库存
 * 8. POST /products                   新增一个全新品类的商品
 */
@RestController
public class ApiController {

    private final MongoDemoService svc;

    public ApiController(MongoDemoService svc) {
        this.svc = svc;
    }

    @PostMapping("/setup")
    public Map<String, Object> setup(@RequestParam(defaultValue = "3000") int products,
                                     @RequestParam(name = "reviews_per_product", defaultValue = "10") int reviewsPerProduct) {
        return svc.setup(products, reviewsPerProduct);
    }

    @GetMapping("/products/{id}")
    public Document product(@PathVariable int id) {
        return svc.getProduct(id);
    }

    @GetMapping("/search")
    public Map<String, Object> search(@RequestParam(defaultValue = "手机") String category,
                                      @RequestParam(defaultValue = "芯片:麒麟 9010") String attr,
                                      @RequestParam(name = "max_price", required = false, defaultValue = "3000") Integer maxPrice,
                                      @RequestParam(defaultValue = "5") int limit) {
        return svc.search(category, attr, maxPrice, limit);
    }

    @PostMapping("/products/{id}/reviews")
    public Map<String, Object> addReview(@PathVariable int id, @RequestBody Map<String, Object> body,
                                         @RequestParam(defaultValue = "false") boolean fail) {
        return svc.addReview(id, body, fail);
    }

    @GetMapping("/products/{id}/reviews")
    public Map<String, Object> reviews(@PathVariable int id, @RequestParam(defaultValue = "1") int page,
                                       @RequestParam(defaultValue = "5") int size) {
        return svc.listReviews(id, page, size);
    }

    @GetMapping("/stats/stars/{id}")
    public Map<String, Object> stars(@PathVariable int id) {
        return svc.stars(id);
    }

    @GetMapping("/stats/categories")
    public List<Document> categories() {
        return svc.categories();
    }

    @PostMapping("/products")
    public Map<String, Object> create(@RequestBody Map<String, Object> body) {
        return svc.createProduct(new Document(body));
    }
}
