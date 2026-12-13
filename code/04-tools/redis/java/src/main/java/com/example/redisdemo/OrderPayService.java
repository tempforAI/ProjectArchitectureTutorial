package com.example.redisdemo;

import org.springframework.stereotype.Service;

import java.time.Duration;
import java.util.Optional;

/** 分布式锁的用法：防止同一个订单被重复支付（比如用户手快连点了三次「支付」） */
@Service
public class OrderPayService {

    private final RedisLock lock;

    public OrderPayService(RedisLock lock) {
        this.lock = lock;
    }

    /** 返回 true 表示支付成功；false 表示有另一个请求正在支付这个订单 */
    public boolean pay(String orderId) {
        String key = "lock:order:" + orderId;
        Optional<String> token = lock.tryLock(key, Duration.ofSeconds(10));
        if (token.isEmpty()) return false;
        try {
            Thread.sleep(1000); // 模拟调用支付渠道，耗时 1 秒
            return true;
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            return false;
        } finally {
            lock.unlock(key, token.get());
        }
    }
}
