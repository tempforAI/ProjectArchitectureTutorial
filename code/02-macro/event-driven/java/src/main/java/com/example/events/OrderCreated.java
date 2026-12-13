package com.example.events;

/**
 * 「订单已创建」事件。事件用过去时命名：它描述一件「已经发生了的事实」，不是一个命令。
 * 订单服务只负责说「有人下单了」，至于谁关心、关心了要做什么，订单服务不知道，也不需要知道。
 *
 * eventId：每个事件的唯一编号，订阅方靠它去重（同一个事件可能被投递两次）。
 */
public record OrderCreated(
        String eventId,
        String eventType,
        String occurredAt,
        String orderId,
        long userId,
        long productId,
        int quantity,
        double amount) {
}
