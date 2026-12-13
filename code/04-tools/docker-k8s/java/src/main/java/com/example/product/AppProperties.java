package com.example.product;

import org.springframework.boot.context.properties.ConfigurationProperties;

/**
 * 所有「部署时才决定」的值都从这里读。
 *
 * 为什么不写死在代码里？因为同一个镜像要跑在开发、测试、生产三套环境，
 * 镜像必须一模一样，不同的只是环境变量。K8s 里这些值来自 ConfigMap 和 Secret，
 * Spring Boot 会把环境变量 APP_PROMO_BANNER 自动对应到 app.promo-banner。
 */
@ConfigurationProperties(prefix = "app")
public record AppProperties(
        String version,          // 镜像版本，滚动更新时用来看「我现在打到的是新版还是旧版」
        String promoBanner,      // 活动文案，来自 ConfigMap
        int lowStockThreshold,   // 库存预警线，来自 ConfigMap
        String dbPassword,       // 数据库密码，来自 Secret，绝不打印明文
        int warmupSeconds        // 启动后预热几秒才接流量，模拟「加载缓存」
) {
}
