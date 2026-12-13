package com.example.layered.controller;

import com.example.layered.domain.BusinessException;
import com.example.layered.domain.Order;
import com.example.layered.service.AdminService;
import com.example.layered.service.NotificationService;
import com.example.layered.service.OrderService;
import com.example.layered.service.ProductService;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.util.List;
import java.util.Map;

/**
 * 表现层：只做三件事
 *   1. 把 HTTP 请求（JSON）翻译成业务层能懂的参数
 *   2. 调用业务层
 *   3. 把结果或错误翻译回 HTTP 响应
 * 这里没有一行业务规则，也绝不直接碰 repository（ArchUnit 测试会检查这一点）。
 */
@RestController
public class OrderController {

    /** HTTP 请求体（DTO）：它的形状由「前端怎么传」决定，可以和业务层的参数不一样 */
    public record ItemDto(long productId, int quantity) {}

    public record PlaceOrderRequest(String userId, List<ItemDto> items) {}

    private final OrderService orderService;
    private final ProductService productService;
    private final NotificationService notificationService;
    private final AdminService adminService;

    public OrderController(OrderService orderService, ProductService productService,
                           NotificationService notificationService, AdminService adminService) {
        this.orderService = orderService;
        this.productService = productService;
        this.notificationService = notificationService;
        this.adminService = adminService;
    }

    @GetMapping("/products")
    public List<Map<String, Object>> products() {
        return productService.listWithStock();
    }

    @PostMapping("/orders")
    public Order placeOrder(@RequestBody PlaceOrderRequest req) {
        System.out.println("[controller] POST /orders 收到请求");
        List<OrderService.Item> items = req.items() == null ? List.of()
                : req.items().stream().map(i -> new OrderService.Item(i.productId(), i.quantity())).toList();
        Order order = orderService.placeOrder(req.userId(), items);
        System.out.println("[controller] 返回 200，订单 " + order.id());
        return order;
    }

    @GetMapping("/orders/{id}")
    public Order getOrder(@PathVariable long id) {
        return orderService.getOrder(id);
    }

    @GetMapping("/notifications")
    public List<String> notifications() {
        return notificationService.sent();
    }

    @PostMapping("/admin/reset")
    public Map<String, Object> reset() {
        adminService.reset();
        return Map.of("message", "数据已重置");
    }

    /** 把业务错误翻译成 HTTP 状态码：这是表现层的职责 */
    @ExceptionHandler(BusinessException.class)
    public ResponseEntity<Map<String, String>> onBusinessError(BusinessException e) {
        HttpStatus status = switch (e.kind()) {
            case NOT_FOUND -> HttpStatus.NOT_FOUND;
            case INVALID -> HttpStatus.BAD_REQUEST;
            case CONFLICT -> HttpStatus.CONFLICT;
        };
        System.out.println("[controller] 返回 " + status.value() + "：" + e.getMessage());
        return ResponseEntity.status(status).body(Map.of("error", e.getMessage()));
    }
}
