package com.example.inventory;

import java.util.Map;

import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

/** 库存服务的接口。只给内部服务调用，网关不对外暴露 /inventory/** */
@RestController
public class InventoryController {
    private final InventoryService inventory;
    private final Chaos chaos;

    public InventoryController(InventoryService inventory, Chaos chaos) {
        this.inventory = inventory;
        this.chaos = chaos;
    }

    public record StockChange(long orderId, long productId, int quantity) {
    }

    @GetMapping("/inventory/{productId}")
    public Map<String, Object> stock(@PathVariable long productId) {
        chaos.apply();
        Integer stock = inventory.stockOf(productId);
        if (stock == null) {
            throw new ApiException(HttpStatus.NOT_FOUND, "没有这个商品的库存");
        }
        return Map.of("productId", productId, "stock", stock);
    }

    @PostMapping("/inventory/deduct")
    public Map<String, Object> deduct(@RequestBody StockChange req) {
        chaos.apply();
        String result = inventory.deduct(req.orderId(), req.productId(), req.quantity());
        return Map.of("orderId", req.orderId(), "result", result, "stock", inventory.stockOf(req.productId()));
    }

    @PostMapping("/inventory/release")
    public Map<String, Object> release(@RequestBody StockChange req) {
        chaos.apply();
        String result = inventory.release(req.orderId(), req.productId(), req.quantity());
        return Map.of("orderId", req.orderId(), "result", result, "stock", inventory.stockOf(req.productId()));
    }
}
