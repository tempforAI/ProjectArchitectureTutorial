package com.example.order;

import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;

import java.util.List;
import java.util.Map;

/** 订单服务对外的 HTTP 接口 */
@RestController
public class OrderController {

    private final OrderService service;

    public OrderController(OrderService service) {
        this.service = service;
    }

    public record PlaceOrder(long userId, long productId, int quantity, boolean failAfterReserve) {}

    @PostMapping("/orders")
    @ResponseStatus(HttpStatus.CREATED)
    public Map<String, Object> place(@RequestBody PlaceOrder req,
                                     @RequestHeader(value = "X-Request-Id", defaultValue = "-") String requestId) {
        return service.placeOrder(requestId, req.userId(), req.productId(), req.quantity(), req.failAfterReserve());
    }

    @GetMapping("/orders/{id}")
    public Map<String, Object> get(@PathVariable long id) {
        return service.getOrder(id);
    }

    /** 查订单只读订单服务自己的库：库存服务挂了，这个接口照样能用（故障隔离） */
    @GetMapping("/orders")
    public List<Map<String, Object>> list() {
        return service.listOrders();
    }

    @GetMapping("/health")
    public Map<String, Object> health() {
        return Map.of("service", "order-service", "status", "UP");
    }
}
