package com.example.inventory;

import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Component;

import java.util.concurrent.ThreadLocalRandom;

/**
 * 「故障注入」开关：让库存服务故意变慢或随机出错。
 * 分布式系统里，网络慢、对方挂掉是家常便饭。用这个开关可以亲眼看到订单服务怎么应对。
 */
@Component
public class Chaos {
    private volatile int delayMs = 0;       // 每个请求额外睡多久
    private volatile double failRate = 0;   // 多大比例的请求直接返回 500

    public void set(int delayMs, double failRate) {
        this.delayMs = Math.max(0, delayMs);
        this.failRate = Math.min(1, Math.max(0, failRate));
    }

    public int getDelayMs() { return delayMs; }

    public double getFailRate() { return failRate; }

    /** 在每个业务接口开头调用 */
    public void maybeMisbehave() {
        if (delayMs > 0) {
            try {
                Thread.sleep(delayMs);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        }
        if (failRate > 0 && ThreadLocalRandom.current().nextDouble() < failRate) {
            throw new ApiException(HttpStatus.INTERNAL_SERVER_ERROR, "库存服务内部错误（故障注入）");
        }
    }
}
