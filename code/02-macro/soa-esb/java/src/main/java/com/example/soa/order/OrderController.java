package com.example.soa.order;

import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Profile;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.*;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicLong;

/**
 * 订单系统（新系统，说 JSON）。它不知道 ERP 在哪、说什么协议，只知道「找总线，调 inventory.xxx」。
 * 注意：扣库存和写订单不在同一个数据库里了，没有本地事务可用。
 * 下单中途失败时，要自己调用 inventory.release 把已经扣掉的库存还回去（补偿）。
 */
@RestController
@Profile("order")
class OrderController {
    record ItemDto(int productId, int quantity) {}

    record PlaceOrderRequest(String userId, List<ItemDto> items) {}

    static class ApiException extends RuntimeException {
        final int status;

        ApiException(int status, String message) {
            super(message);
            this.status = status;
        }
    }

    static class BusException extends ApiException {
        BusException(int status, String message) {
            super(status, message);
        }
    }

    private final String busUrl;
    private final ObjectMapper json = new ObjectMapper();
    private final HttpClient http = HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(3)).build();
    private final Map<Long, Map<String, Object>> orders = new ConcurrentHashMap<>();
    private final AtomicLong ids = new AtomicLong();

    OrderController(@Value("${soa.bus-url}") String busUrl) {
        this.busUrl = busUrl;
    }

    /** 所有对外调用都走总线：POST {busUrl}/bus/call/{service} */
    private Map<String, Object> bus(String service, Map<String, Object> body) {
        try {
            HttpRequest req = HttpRequest.newBuilder(URI.create(busUrl + "/bus/call/" + service))
                    .timeout(Duration.ofSeconds(15)).header("Content-Type", "application/json")
                    .POST(HttpRequest.BodyPublishers.ofString(json.writeValueAsString(body))).build();
            HttpResponse<String> resp = http.send(req, HttpResponse.BodyHandlers.ofString());
            Map<String, Object> data = json.readValue(resp.body(), new TypeReference<>() {});
            if (resp.statusCode() != 200) {
                throw new BusException(resp.statusCode(), String.valueOf(data.getOrDefault("error", "总线调用失败")));
            }
            return data;
        } catch (BusException e) {
            throw e;
        } catch (Exception e) {
            throw new BusException(503, "总线不可用");
        }
    }

    @PostMapping("/orders")
    Map<String, Object> placeOrder(@RequestBody PlaceOrderRequest req) {
        if (req.items() == null || req.items().isEmpty()) throw new ApiException(400, "购物车是空的");
        List<ItemDto> reserved = new ArrayList<>();
        List<Map<String, Object>> lines = new ArrayList<>();
        try {
            for (ItemDto it : req.items()) {
                Map<String, Object> p = bus("inventory.getProduct", Map.of("productId", it.productId()));
                Map<String, Object> r = bus("inventory.reserve",
                        orderedMap("productId", it.productId(), "quantity", it.quantity()));
                if (!Boolean.TRUE.equals(r.get("ok"))) {
                    throw new ApiException(409, "库存不足：" + p.get("name") + " 只剩 " + r.get("left") + " 件");
                }
                reserved.add(it);
                Map<String, Object> line = orderedMap("productId", it.productId(), "name", p.get("name"));
                line.put("price", p.get("price"));
                line.put("quantity", it.quantity());
                lines.add(line);
            }
        } catch (ApiException e) {
            for (ItemDto it : reserved) {           // 补偿：把前面扣掉的库存还回去
                try {
                    bus("inventory.release", orderedMap("productId", it.productId(), "quantity", it.quantity()));
                } catch (BusException ignored) {
                    System.out.println("[order] 补偿失败，需要人工处理：商品 " + it.productId() + " × " + it.quantity());
                }
            }
            if (e instanceof BusException) {
                throw e.status == 404 ? new ApiException(404, e.getMessage())
                        : new ApiException(503, "下单失败：" + e.getMessage());
            }
            throw e;
        }
        int amount = lines.stream().mapToInt(l -> (Integer) l.get("price") * (Integer) l.get("quantity")).sum();
        int discount = amount >= 300 ? 30 : 0;
        long id = ids.incrementAndGet();
        Map<String, Object> order = orderedMap("id", id, "userId", req.userId());
        order.put("lines", lines);
        order.put("amount", amount);
        order.put("discount", discount);
        order.put("total", amount - discount);
        order.put("status", "CREATED");
        orders.put(id, order);
        System.out.println("[order] 订单 " + id + " 已创建，应付 " + (amount - discount));
        return order;
    }

    @GetMapping("/orders/{id}")
    Map<String, Object> getOrder(@PathVariable long id) {
        Map<String, Object> o = orders.get(id);
        if (o == null) throw new ApiException(404, "订单不存在：" + id);
        return o;
    }

    @PostMapping("/admin/reset")
    Map<String, String> reset() {
        orders.clear();
        ids.set(0);
        return Map.of("message", "订单已重置");
    }

    @ExceptionHandler(ApiException.class)
    ResponseEntity<Map<String, String>> onError(ApiException e) {
        return ResponseEntity.status(e.status).body(Map.of("error", e.getMessage()));
    }

    private static Map<String, Object> orderedMap(String k1, Object v1, String k2, Object v2) {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put(k1, v1);
        m.put(k2, v2);
        return m;
    }
}
