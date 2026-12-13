package com.example.product;

import org.springframework.boot.actuate.health.Health;
import org.springframework.boot.actuate.health.HealthIndicator;
import org.springframework.boot.context.event.ApplicationReadyEvent;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

import java.time.Instant;

/**
 * 「能不能接客」的开关，会被放进 readiness 探针里（见 application.yml 的 health.group.readiness）。
 *
 * 两种情况要暂时不接客：
 * 1. 刚启动还在预热（比如把热门商品加载进本地缓存），这时候来请求会很慢；
 * 2. 运维手动下线（模拟依赖的数据库挂了），这时候进程还活着，只是暂时干不了活。
 *
 * 注意它只影响 readiness，不影响 liveness：
 * readiness 失败 → K8s 只是把这个 Pod 从 Service 里摘掉，不再转流量过来；
 * liveness 失败 → K8s 会直接重启容器。预热中被重启就永远启动不起来了，所以两者一定要分开。
 */
@Component("traffic")
public class TrafficSwitch implements HealthIndicator {

    private final int warmupSeconds;
    // 预热结束的时间点；应用完全启动之前是 null，表示还没开始预热
    private volatile Instant readyAt = null;
    private volatile boolean manualOff = false;

    public TrafficSwitch(AppProperties props) {
        this.warmupSeconds = props.warmupSeconds();
    }

    /** Web 服务器已经起来、能响应请求了，从这一刻开始计算预热时间 */
    @EventListener(ApplicationReadyEvent.class)
    public void startWarmup() {
        this.readyAt = Instant.now().plusSeconds(warmupSeconds);
    }

    public void setManualOff(boolean off) {
        this.manualOff = off;
    }

    public boolean warmedUp() {
        Instant t = readyAt;
        return t != null && Instant.now().isAfter(t);
    }

    @Override
    public Health health() {
        if (!warmedUp()) {
            return Health.outOfService().withDetail("reason", "warming_up").build();
        }
        if (manualOff) {
            return Health.outOfService().withDetail("reason", "manual_off").build();
        }
        return Health.up().build();
    }
}
