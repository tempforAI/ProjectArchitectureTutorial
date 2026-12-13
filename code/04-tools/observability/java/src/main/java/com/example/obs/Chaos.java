package com.example.obs;

import org.springframework.stereotype.Component;

/**
 * 故障注入开关：让下单按一定比例失败、或者变慢。
 * 用来在演示时「制造事故」，看看指标、日志、链路分别是怎么把问题暴露出来的。
 */
@Component
public class Chaos {
    private volatile double errorRate = 0.0;   // 支付失败的比例，0 ~ 1
    private volatile long slowMs = 0;          // 支付额外变慢多少毫秒

    public double errorRate() {
        return errorRate;
    }

    public long slowMs() {
        return slowMs;
    }

    public void set(double errorRate, long slowMs) {
        this.errorRate = Math.max(0, Math.min(1, errorRate));
        this.slowMs = Math.max(0, slowMs);
    }
}
