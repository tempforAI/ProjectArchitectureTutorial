package com.example.shop.inventory;

import java.util.Map;

/** inventory 模块的公开接口 */
public interface InventoryApi {
    /** 预留（扣减）库存；不够就抛 InsufficientStockException。必须在调用方的事务里执行 */
    void reserve(long productId, int quantity);

    Map<Long, Integer> stockLevels();
}
