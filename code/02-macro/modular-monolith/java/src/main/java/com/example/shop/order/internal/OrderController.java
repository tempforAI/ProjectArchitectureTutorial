package com.example.shop.order.internal;

import com.example.shop.admin.ResetRequested;
import com.example.shop.inventory.InsufficientStockException;
import org.springframework.context.event.EventListener;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.*;

import java.util.List;
import java.util.Map;

@RestController
class OrderController {
    record PlaceOrderRequest(String userId, List<OrderManagement.Item> items) {}

    private final OrderManagement orders;
    private final JdbcTemplate jdbc;

    OrderController(OrderManagement orders, JdbcTemplate jdbc) {
        this.orders = orders;
        this.jdbc = jdbc;
    }

    @PostMapping("/orders")
    Map<String, Object> place(@RequestBody PlaceOrderRequest req) {
        return orders.placeOrder(req.userId(), req.items());
    }

    @GetMapping("/orders/{id}")
    Map<String, Object> get(@PathVariable long id) {
        return orders.getOrder(id);
    }

    @ExceptionHandler(OrderException.class)
    ResponseEntity<Map<String, String>> onOrderError(OrderException e) {
        return ResponseEntity.status(e.status).body(Map.of("error", e.getMessage()));
    }

    /** inventory 模块公开的异常，在这里翻译成 HTTP 409 */
    @ExceptionHandler(InsufficientStockException.class)
    ResponseEntity<Map<String, String>> onStock(InsufficientStockException e) {
        return ResponseEntity.status(409).body(Map.of("error", e.getMessage()));
    }

    @EventListener
    void on(ResetRequested e) {
        jdbc.update("DELETE FROM orders_line");
        jdbc.update("DELETE FROM orders_order");
        jdbc.update("ALTER TABLE orders_order ALTER COLUMN id RESTART WITH 1");
    }
}
