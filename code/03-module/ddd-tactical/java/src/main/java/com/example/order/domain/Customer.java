package com.example.order.domain;

import com.example.order.domain.Ids.CustomerId;

/**
 * 另一个聚合：顾客。订单里只保存 CustomerId，不直接持有 Customer 对象。
 * 聚合之间用 ID 引用，这样每个聚合可以单独加载、单独保存，边界清楚。
 */
public record Customer(CustomerId id, String name, Level level) {

    public enum Level {
        NORMAL(100), SILVER(98), GOLD(95);

        public final int pricePercent;

        Level(int pricePercent) {
            this.pricePercent = pricePercent;
        }
    }
}
