package com.example.registry;

import org.springframework.boot.context.properties.ConfigurationProperties;

/**
 * 从配置中心读来的业务配置（前缀 inventory）。
 *
 * 为什么能「动态刷新」：Spring Cloud Consul 会监听 Consul 里这个 key 的变化，
 * 一旦变了就发布一个刷新事件，所有 @ConfigurationProperties 对象会被重新绑定，拿到新值。
 * 注意这里必须是「有 setter 的普通类」，不能写成 record（record 创建后就不能再改了）。
 *
 * 另一种常见写法是 @Value("${inventory.banner}") 配合 @RefreshScope，效果一样。
 */
@ConfigurationProperties(prefix = "inventory")
public class InventoryProperties {
    /** 库存低于多少算「库存紧张」 */
    private int lowStockThreshold = 10;
    /** 秒杀活动开关 */
    private boolean flashSaleEnabled = false;
    /** 活动文案 */
    private String banner = "日常价";

    public int getLowStockThreshold() { return lowStockThreshold; }
    public void setLowStockThreshold(int v) { this.lowStockThreshold = v; }
    public boolean isFlashSaleEnabled() { return flashSaleEnabled; }
    public void setFlashSaleEnabled(boolean v) { this.flashSaleEnabled = v; }
    public String getBanner() { return banner; }
    public void setBanner(String v) { this.banner = v; }
}
