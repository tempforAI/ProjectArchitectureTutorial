package com.example.product;

import java.math.BigDecimal;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class ProductController {
    private final JdbcTemplate jdbc;
    private final InventoryClient inventory;
    private final RecommendationClient recommendations;

    public ProductController(JdbcTemplate jdbc, InventoryClient inventory, RecommendationClient recommendations) {
        this.jdbc = jdbc;
        this.inventory = inventory;
        this.recommendations = recommendations;
    }

    @GetMapping("/products")
    public List<Map<String, Object>> list() {
        return jdbc.query("SELECT id, name, price FROM product ORDER BY id",
                (rs, i) -> Map.of("id", rs.getLong("id"), "name", rs.getString("name"), "price", rs.getBigDecimal("price")));
    }

    /**
     * 商品详情 = 商品服务自己的数据 + 库存服务的库存。
     * 以前一条 SQL JOIN 就拿到了，拆开以后要多一次网络调用（这就是「数据分家」的代价）。
     * withStock=false 给订单服务用：它只要价格，不要库存，省一次调用。
     */
    @GetMapping("/products/{id}")
    public Map<String, Object> detail(@PathVariable long id, @RequestParam(defaultValue = "true") boolean withStock) {
        List<Map<String, Object>> rows = jdbc.queryForList(
                "SELECT id, name, price, description FROM product WHERE id = ?", id);
        if (rows.isEmpty()) {
            throw new ApiException(HttpStatus.NOT_FOUND, "商品不存在");
        }
        Map<String, Object> r = rows.get(0);
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("id", ((Number) r.get("id")).longValue());
        body.put("name", r.get("name"));
        body.put("price", (BigDecimal) r.get("price"));
        body.put("description", r.get("description"));
        if (withStock) {           // 订单服务查价格时传 false，不需要库存和推荐
            InventoryClient.StockResult stock = inventory.stockOf(id);
            body.put("stock", stock.stock());
            if (stock.error() != null) {
                // 库存服务挂了或熔断了：商品详情照样能看，只是库存显示「暂时无法获取」
                body.put("stockError", stock.error());
            }
            RecommendationClient.Recommendation rec = recommendations.recommend(id);
            body.put("recommendations", namesOf(rec.productIds().stream().filter(x -> x != id).toList()));
            body.put("recommendationSource", rec.source());
            body.put("breakers", Map.of("inventory", inventory.state(), "recommendation", recommendations.state()));
        }
        body.put("servedBy", "product-service");
        return body;
    }

    private List<String> namesOf(List<Long> ids) {
        return ids.stream().map(pid -> jdbc.query("SELECT name FROM product WHERE id = ?",
                rs -> rs.next() ? rs.getString(1) : "?", pid)).toList();
    }
}
