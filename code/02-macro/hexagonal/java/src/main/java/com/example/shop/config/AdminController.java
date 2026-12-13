package com.example.shop.config;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.Map;

/** 演示用的管理接口：看看当前插的是哪个存储适配器；重置数据 */
@RestController
class AdminController {
    private final Adapters adapters;

    AdminController(Adapters adapters) {
        this.adapters = adapters;
    }

    @GetMapping("/admin/storage")
    Map<String, String> storage() {
        return Map.of("storage", adapters.storage(), "orderRepository",
                adapters.orders().getClass().getSimpleName());
    }

    @PostMapping("/admin/reset")
    Map<String, String> reset() {
        adapters.reset().run();
        return Map.of("message", "数据已重置");
    }
}
