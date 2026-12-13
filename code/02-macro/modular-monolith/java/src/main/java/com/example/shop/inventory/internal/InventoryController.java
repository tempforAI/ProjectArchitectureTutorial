package com.example.shop.inventory.internal;

import com.example.shop.inventory.InventoryApi;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.Map;

@RestController
class InventoryController {
    private final InventoryApi inventory;

    InventoryController(InventoryApi inventory) {
        this.inventory = inventory;
    }

    @GetMapping("/inventory")
    Map<Long, Integer> stock() {
        return inventory.stockLevels();
    }
}
