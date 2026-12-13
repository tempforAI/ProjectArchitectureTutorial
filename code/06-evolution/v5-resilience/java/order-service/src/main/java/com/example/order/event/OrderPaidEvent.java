package com.example.order.event;

import java.math.BigDecimal;

import com.example.order.order.Order;

/**
 * v3 新增：「订单已支付」事件。支付回调只负责把它发出去，后面的事交给各个消费者。
 *
 * eventId 用「事件类型 + 订单号」拼出来，而不是随机生成：
 * 同一个订单不管发了几次这个事件（支付平台重复回调、手动重发），eventId 都一样，
 * 消费者靠它识别「这件事我做过了」。
 */
public record OrderPaidEvent(String eventId, long orderId, long userId, long productId, int quantity,
                             BigDecimal amount) {
    public static OrderPaidEvent of(Order o) {
        return new OrderPaidEvent("ORDER_PAID:" + o.id(), o.id(), o.userId(), o.productId(), o.quantity(), o.amount());
    }
}
