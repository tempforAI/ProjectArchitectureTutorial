package com.example.esdemo;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import java.io.IOException;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * 接口和 Python 版一一对应。
 * 1. POST /setup                   建库造数据（主库 + ES）
 * 2. GET  /analyze?text=...        看分词：standard vs cjk
 * 3. GET  /search?q=...            商品搜索：全文匹配 + 过滤 + 排序 + 聚合 + 高亮
 * 4. GET  /compare?q=...           数据库 LIKE vs ES
 * 5. PUT  /products/{id}/price     改价格：dual（双写）、dual_fail（双写但 ES 失败）、outbox（发件箱）
 * 6. GET  /products/{id}           主库和 ES 是否一致
 * 7. POST /reindex                 全量重建 + 别名切换
 */
@RestController
public class ApiController {

    private final EsService es;
    private final SyncService sync;
    private final ProductRepository repo;

    public ApiController(EsService es, SyncService sync, ProductRepository repo) {
        this.es = es;
        this.sync = sync;
        this.repo = repo;
    }

    @PostMapping("/setup")
    public Map<String, Object> setup(@RequestParam(defaultValue = "20000") int n) throws IOException {
        return sync.setup(n);
    }

    @GetMapping("/analyze")
    public Map<String, Object> analyze(@RequestParam(defaultValue = "华为无线蓝牙耳机") String text) throws IOException {
        Map<String, Object> r = new LinkedHashMap<>();
        r.put("text", text);
        r.put("tokens", es.analyze(text));
        return r;
    }

    @GetMapping("/search")
    public Map<String, Object> search(@RequestParam(defaultValue = "降噪耳机") String q,
                                      @RequestParam(required = false) String brand,
                                      @RequestParam(name = "min_price", required = false) Double minPrice,
                                      @RequestParam(name = "max_price", required = false) Double maxPrice,
                                      @RequestParam(defaultValue = "relevance") String sort,
                                      @RequestParam(defaultValue = "1") int page,
                                      @RequestParam(defaultValue = "5") int size) throws IOException {
        return es.search(q, brand, minPrice, maxPrice, sort, page, size);
    }

    @GetMapping("/compare")
    @SuppressWarnings("unchecked")
    public Map<String, Object> compare(@RequestParam(defaultValue = "降噪耳机") String q) throws IOException {
        long t0 = System.nanoTime();
        List<String> likeTop = repo.likeTop(q, 3);
        long likeTotal = repo.likeCount(q);
        double likeMs = Math.round((System.nanoTime() - t0) / 1e5) / 10.0;
        Map<String, Object> r = es.search(q, null, null, null, "relevance", 1, 3);

        Map<String, Object> like = new LinkedHashMap<>();
        like.put("total", likeTotal);
        like.put("ms", likeMs);
        like.put("top", likeTop);
        Map<String, Object> esPart = new LinkedHashMap<>();
        esPart.put("total", r.get("total"));
        esPart.put("ms", r.get("tookMs"));
        esPart.put("top", ((List<Map<String, Object>>) r.get("hits")).stream().map(h -> h.get("title")).toList());
        Map<String, Object> out = new LinkedHashMap<>();
        out.put("q", q);
        out.put("like", like);
        out.put("es", esPart);
        return out;
    }

    @PutMapping("/products/{id}/price")
    public Map<String, Object> updatePrice(@PathVariable long id, @RequestParam double price,
                                           @RequestParam(defaultValue = "dual") String mode) throws IOException {
        return sync.updatePrice(id, price, mode);
    }

    @GetMapping("/products/{id}")
    public Map<String, Object> get(@PathVariable long id) throws IOException {
        return sync.compareOne(id);
    }

    @PostMapping("/reindex")
    public Map<String, Object> reindex() throws IOException {
        return sync.reindex();
    }
}
