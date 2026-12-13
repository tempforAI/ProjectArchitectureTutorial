package com.example.registry;

import org.springframework.boot.actuate.health.Health;
import org.springframework.boot.actuate.health.HealthIndicator;
import org.springframework.stereotype.Component;

import java.util.concurrent.atomic.AtomicBoolean;

/**
 * 一个可以手动「弄坏」的健康检查项，用来演示：实例不健康时，注册中心会把它从可用列表里摘掉。
 *
 * Spring Boot 会把所有 HealthIndicator 的结果汇总到 /actuator/health：
 * 只要有一个是 DOWN，整个接口就返回 HTTP 503，Consul 的健康检查就判定这个实例「critical（不健康）」。
 *
 * 真实项目里你不会写这样的开关，而是让它检查真正的依赖：数据库连得上吗、磁盘满了没有。
 * （Spring Boot 已经内置了数据库、Redis、磁盘空间等检查项。）
 */
@Component("demoSwitch")
public class HealthSwitch implements HealthIndicator {
    private final AtomicBoolean healthy = new AtomicBoolean(true);

    public void set(boolean up) { healthy.set(up); }

    public boolean isUp() { return healthy.get(); }

    @Override
    public Health health() {
        return healthy.get() ? Health.up().build()
                : Health.down().withDetail("reason", "手动设置为不健康（演示用）").build();
    }
}
