package com.example.order.order;

import java.util.LinkedHashMap;
import java.util.Map;

import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

import com.example.order.common.ApiException;
import com.example.order.fulfillment.FulfillmentService;

@RestController
public class OrderController {
    public record OrderRequest(long userId, long productId, Integer quantity) {
    }

    private final OrderService orders;
    private final FulfillmentService fulfillment;

    public OrderController(OrderService orders, FulfillmentService fulfillment) {
        this.orders = orders;
        this.fulfillment = fulfillment;
    }

    @PostMapping("/orders")
    public Map<String, Object> place(@RequestBody OrderRequest req) {
        long start = System.nanoTime();
        Order o = orders.placeOrder(req.userId(), req.productId(), req.quantity() == null ? 1 : req.quantity());
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("orderId", o.id());
        body.put("status", o.status());
        body.put("amount", o.amount());
        body.put("costMs", (System.nanoTime() - start) / 100_000 / 10.0);
        return body;
    }

    /** 订单详情，顺便带上支付之后那几件事的结果：积分、短信、物流单号 */
    @GetMapping("/orders/{id}")
    public Map<String, Object> get(@PathVariable long id) {
        Order o = orders.find(id).orElseThrow(() -> new ApiException(HttpStatus.NOT_FOUND, "订单不存在"));
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("orderId", o.id());
        body.put("userId", o.userId());
        body.put("productId", o.productId());
        body.put("quantity", o.quantity());
        body.put("amount", o.amount());
        body.put("status", o.status());
        body.put("cancelReason", orders.cancelReasonOf(o.id()));
        body.put("tradeNo", o.tradeNo());
        body.put("createdAt", o.createdAt());
        body.put("paidAt", o.paidAt());
        body.put("userPoints", fulfillment.pointsOf(o.userId()));
        body.put("smsSent", fulfillment.smsCountOf(o.id()));
        body.put("trackingNo", fulfillment.trackingNoOf(o.id()));
        return body;
    }

    @GetMapping("/users/{userId}/points")
    public Map<String, Object> points(@PathVariable long userId) {
        return Map.of("userId", userId, "points", fulfillment.pointsOf(userId));
    }
}
