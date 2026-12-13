package com.example.rdbmsdemo;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import java.util.Map;

/**
 * 接口和 Python 版一一对应。{db} 是 mysql 或 pg。
 * 1. POST /{db}/setup        建表、造数据（订单 30 万行、商品属性 5 万行）
 * 2. GET  /{db}/index-demo   同一条查询，加索引前后的执行计划和耗时
 * 3. GET  /{db}/isolation    事务隔离级别：读已提交 vs 可重复读
 * 4. POST /{db}/stock-demo   200 人同时抢 100 件库存：朴素写法 / 悲观锁 / 乐观锁 / 条件更新
 * 5. GET  /{db}/json-demo    JSON 查询：MySQL 的 JSON + 生成列 / 多值索引 vs PostgreSQL 的 JSONB + GIN 索引
 */
@RestController
public class ApiController {

    private final DemoService demo;
    private final StockService stock;

    public ApiController(DemoService demo, StockService stock) {
        this.demo = demo;
        this.stock = stock;
    }

    @PostMapping("/{db}/setup")
    public Map<String, Object> setup(@PathVariable String db) throws Exception {
        return demo.setup(db);
    }

    @GetMapping("/{db}/index-demo")
    public Map<String, Object> indexDemo(@PathVariable String db) throws Exception {
        return demo.indexDemo(db);
    }

    @GetMapping("/{db}/isolation")
    public Map<String, Object> isolation(@PathVariable String db,
                                         @RequestParam(defaultValue = "READ COMMITTED") String level) throws Exception {
        return demo.isolation(db, level);
    }

    @PostMapping("/{db}/stock-demo")
    public Map<String, Object> stockDemo(@PathVariable String db,
                                         @RequestParam(defaultValue = "naive") String mode,
                                         @RequestParam(defaultValue = "200") int buyers) throws Exception {
        return stock.run(db, mode, buyers);
    }

    @GetMapping("/{db}/json-demo")
    public Map<String, Object> jsonDemo(@PathVariable String db) throws Exception {
        return demo.jsonDemo(db);
    }
}
