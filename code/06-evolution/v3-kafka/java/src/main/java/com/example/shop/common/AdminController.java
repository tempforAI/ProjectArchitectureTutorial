package com.example.shop.common;

import java.util.Map;

import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import com.example.shop.event.EventPublisher;
import com.example.shop.event.OrderPaidEvent;
import com.example.shop.fulfillment.FulfillmentService;
import com.example.shop.order.Order;
import com.example.shop.order.OrderService;

/** v3 新增：两个演示用的管理接口（真实项目里要加权限控制） */
@RestController
public class AdminController {
    private final OrderService orders;
    private final EventPublisher publisher;
    private final FulfillmentService fulfillment;

    public AdminController(OrderService orders, EventPublisher publisher, FulfillmentService fulfillment) {
        this.orders = orders;
        this.publisher = publisher;
        this.fulfillment = fulfillment;
    }

    /** 把某个已支付订单的事件再发一次，用来验证消费者的幂等 */
    @PostMapping("/admin/orders/{id}/republish")
    public Map<String, Object> republish(@PathVariable long id) {
        Order o = orders.find(id).orElseThrow(() -> new ApiException(HttpStatus.NOT_FOUND, "订单不存在"));
        if (!"PAID".equals(o.status())) {
            throw new ApiException(HttpStatus.CONFLICT, "订单还没支付");
        }
        publisher.publish(OrderPaidEvent.of(o));
        return Map.of("message", "已重新发送事件 ORDER_PAID:" + id);
    }

    /** 模拟物流公司接口挂掉 / 恢复：POST /admin/logistics?up=false */
    @PostMapping("/admin/logistics")
    public Map<String, Object> logistics(@RequestParam boolean up) {
        fulfillment.setLogisticsUp(up);
        return Map.of("logisticsUp", up);
    }
}
