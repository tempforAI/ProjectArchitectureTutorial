package com.example.order.payment;

import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;

import com.example.order.common.ApiException;
import com.example.order.event.EventPublisher;
import com.example.order.event.OrderPaidEvent;
import com.example.order.order.Order;
import com.example.order.order.OrderService;

/** 支付回调：和 v3 一样，改状态 + 发「订单已支付」消息就返回（v2 的热销榜这一版省略了） */
@Service
public class PaymentService {
    private final OrderService orders;
    private final EventPublisher publisher;

    public PaymentService(OrderService orders, EventPublisher publisher) {
        this.orders = orders;
        this.publisher = publisher;
    }

    public Map<String, Object> handleCallback(long orderId, String tradeNo, BigDecimal amount) {
        Order o = orders.find(orderId).orElseThrow(() -> new ApiException(HttpStatus.NOT_FOUND, "订单不存在"));
        if (amount == null || o.amount().compareTo(amount) != 0) {
            throw new ApiException(HttpStatus.BAD_REQUEST, "支付金额和订单金额不一致");
        }
        if ("CANCELLED".equals(o.status()) || "PENDING".equals(o.status())) {
            throw new ApiException(HttpStatus.CONFLICT, "订单状态是 " + o.status() + "，不能支付");
        }
        boolean first = orders.markPaid(orderId, tradeNo);
        long t = System.nanoTime();
        publisher.publish(OrderPaidEvent.of(o));
        List<Map<String, Object>> steps = new ArrayList<>();
        steps.add(Map.of("step", "发送「订单已支付」消息到 Kafka", "costMs", (System.nanoTime() - t) / 100_000 / 10.0));
        Map<String, Object> result = new LinkedHashMap<>();
        result.put("orderId", orderId);
        result.put("status", "PAID");
        result.put("duplicate", !first);
        result.put("steps", steps);
        return result;
    }
}
