package com.example.events;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.http.HttpStatus;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

import java.time.Instant;
import java.util.*;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.TimeUnit;

/**
 * 订单服务（APP_ROLE=order）。下单只做两件事：存订单，发一个 OrderCreated 事件。
 * 它不调用库存、积分、通知中的任何一个，所以那些服务慢了、挂了，下单都不受影响。
 */
@RestController
@ConditionalOnProperty(name = "app.role", havingValue = "order")
public class OrderController {
    private static final Logger log = LoggerFactory.getLogger(OrderController.class);

    private final KafkaTemplate<String, String> kafka;
    private final ObjectMapper json;
    private final String topic;
    // 演示用：订单存在内存里。真实项目存数据库，而且要用「本地消息表 / Outbox」保证存订单和发事件一起成功（见正文）
    private final Map<String, OrderCreated> orders = new ConcurrentHashMap<>();

    public OrderController(KafkaTemplate<String, String> kafka, ObjectMapper json, @Value("${app.topic}") String topic) {
        this.kafka = kafka;
        this.json = json;
        this.topic = topic;
    }

    public record PlaceOrder(long userId, long productId, int quantity, double amount) {}

    @PostMapping("/orders")
    @ResponseStatus(HttpStatus.ACCEPTED)
    public Map<String, Object> place(@RequestBody PlaceOrder req) throws Exception {
        long start = System.nanoTime();
        String orderId = "ORD-" + UUID.randomUUID().toString().substring(0, 8);
        OrderCreated event = new OrderCreated(UUID.randomUUID().toString(), "OrderCreated", Instant.now().toString(),
                orderId, req.userId(), req.productId(), req.quantity(), req.amount());
        orders.put(orderId, event);
        publish(event);
        double costMs = Math.round((System.nanoTime() - start) / 100_000.0) / 10.0;
        log.info("下单 {}，已发布 OrderCreated，耗时 {} ms", orderId, costMs);
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("orderId", orderId);
        body.put("eventId", event.eventId());
        body.put("status", "CREATED");
        body.put("costMs", costMs);
        body.put("message", "订单已创建。库存、积分、通知会各自收到事件后处理，下单接口不等它们");
        return body;
    }

    /** 演示用：把某个订单的事件原样再发一次，模拟「网络抖动导致同一条消息被投递两次」 */
    @PostMapping("/admin/republish/{orderId}")
    public Map<String, Object> republish(@PathVariable String orderId) throws Exception {
        OrderCreated event = orders.get(orderId);
        if (event == null) {
            throw new ResponseStatusException(HttpStatus.NOT_FOUND, "订单不存在");
        }
        publish(event);
        return Map.of("message", "同一个事件（eventId 不变）又发了一次", "eventId", event.eventId());
    }

    @GetMapping("/orders")
    public Collection<OrderCreated> list() {
        return orders.values();
    }

    @GetMapping("/state")
    public Map<String, Object> state() {
        return Map.of("service", "order", "orders", orders.size());
    }

    private void publish(OrderCreated event) throws JsonProcessingException, Exception {
        // key = orderId：同一个订单的所有事件进同一个分区，保证顺序。
        // .get() 等 Kafka 确认写入成功（一般只要几毫秒），确认之后才告诉用户「下单成功」
        kafka.send(topic, event.orderId(), json.writeValueAsString(event)).get(5, TimeUnit.SECONDS);
    }
}
