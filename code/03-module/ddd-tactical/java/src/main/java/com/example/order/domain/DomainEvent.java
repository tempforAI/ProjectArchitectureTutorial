package com.example.order.domain;

import com.example.order.domain.Ids.CustomerId;
import com.example.order.domain.Ids.OrderId;

/**
 * 领域事件：聚合里「已经发生的、业务关心的事」，用过去时命名。
 * 聚合只负责「记下」事件，由应用服务在保存成功后统一发布（见 PlaceOrderService）。
 */
public sealed interface DomainEvent {

    record OrderPlaced(OrderId orderId, CustomerId customerId, Money payable, int itemCount) implements DomainEvent {
    }

    record OrderPaid(OrderId orderId, Money amount) implements DomainEvent {
    }

    record OrderCancelled(OrderId orderId, String reason, boolean refundNeeded) implements DomainEvent {
    }
}
