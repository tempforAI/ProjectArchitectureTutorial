package com.example.order.client;

/**
 * v5 新增：熔断器打开，请求根本没发出去。
 * 和 RemoteCallException（发出去了但不知道结果）不一样：这里能确定对方什么都没做，所以不需要补偿。
 */
public class BreakerOpenException extends RuntimeException {
    public BreakerOpenException(String message) {
        super(message);
    }
}
