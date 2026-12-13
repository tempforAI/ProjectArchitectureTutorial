package com.example.order.common;

import java.util.Map;

import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import com.example.order.event.EventPublisher;
import com.example.order.event.OrderPaidEvent;
import com.example.order.fulfillment.FulfillmentService;
import com.example.order.fulfillment.IdempotentRunner;
import com.example.order.order.Order;
import com.example.order.order.OrderService;
import com.example.order.client.InventoryClient;
import com.example.order.seckill.SeckillService;

/** 演示用的管理接口（真实项目里不会通过公网网关暴露，还要加权限控制） */
@RestController
public class AdminController {
    private final OrderService orders;
    private final EventPublisher publisher;
    private final FulfillmentService fulfillment;
    private final IdempotentRunner consumers;
    private final SeckillService seckill;
    private final InventoryClient inventory;

    public AdminController(OrderService orders, EventPublisher publisher, FulfillmentService fulfillment,
                           IdempotentRunner consumers, SeckillService seckill, InventoryClient inventory) {
        this.orders = orders;
        this.publisher = publisher;
        this.fulfillment = fulfillment;
        this.consumers = consumers;
        this.seckill = seckill;
        this.inventory = inventory;
    }

    @PostMapping("/admin/orders/{id}/republish")
    public Map<String, Object> republish(@PathVariable long id) {
        Order o = orders.find(id).orElseThrow(() -> new ApiException(HttpStatus.NOT_FOUND, "订单不存在"));
        if (!"PAID".equals(o.status())) {
            throw new ApiException(HttpStatus.CONFLICT, "订单还没支付");
        }
        publisher.publish(OrderPaidEvent.of(o));
        return Map.of("message", "已重新发送事件 ORDER_PAID:" + id);
    }

    @PostMapping("/admin/logistics")
    public Map<String, Object> logistics(@RequestParam boolean up) {
        fulfillment.setLogisticsUp(up);
        return Map.of("logisticsUp", up);
    }

    /** v4 新增：模拟「库存扣完以后订单服务出错」，用来演示补偿 */
    @PostMapping("/admin/fail-after-deduct")
    public Map<String, Object> failAfterDeduct(@RequestParam boolean on) {
        orders.setFailAfterDeduct(on);
        return Map.of("failAfterDeduct", on);
    }

    @GetMapping("/stats")
    public Map<String, Object> stats() {
        return Map.of("consumers", consumers.stats(), "seckill", seckill.stats(),
                "breakers", Map.of("inventory", inventory.state()));
    }
}
