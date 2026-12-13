package com.example.kafkademo;

import org.springframework.web.bind.annotation.*;

import java.util.*;
import java.util.concurrent.atomic.AtomicLong;

@RestController
public class ApiController {

    private final OrderEventProducer producer;
    private final PointsConsumer points;
    private final Stats stats;
    private final AtomicLong orderSeq = new AtomicLong(System.currentTimeMillis() % 100000 * 100);

    public ApiController(OrderEventProducer producer, PointsConsumer points, Stats stats) {
        this.producer = producer;
        this.points = points;
        this.stats = stats;
    }

    public record CreateOrder(long userId, long amount) {}

    public record NewEvent(String type, long userId, long amount, String demo) {}

    /** 下单：生成订单号，发出 CREATED 事件 */
    @PostMapping("/orders")
    public Map<String, Object> createOrder(@RequestBody CreateOrder req) {
        String orderId = "O" + orderSeq.incrementAndGet();
        return producer.send(orderId, req.userId(), "CREATED", req.amount(), null);
    }

    /** 给已有订单追加事件：PAID / SHIPPED；demo 字段用来触发「重复投递」「毒消息」演示 */
    @PostMapping("/orders/{orderId}/events")
    public Map<String, Object> addEvent(@PathVariable String orderId, @RequestBody NewEvent req) {
        return producer.send(orderId, req.userId(), req.type(), req.amount(), req.demo());
    }

    /** 一口气造 n 个订单，每个订单依次发 CREATED、PAID、SHIPPED，并且不同订单的事件交错着发 */
    @PostMapping("/demo/burst")
    public Map<String, Object> burst(@RequestParam(defaultValue = "6") int orders,
                                     @RequestParam(defaultValue = "9000") long userId) {
        List<String> ids = new ArrayList<>();
        for (int i = 0; i < orders; i++) ids.add("O" + orderSeq.incrementAndGet());
        Map<String, Object> partitions = new LinkedHashMap<>();
        for (String type : List.of("CREATED", "PAID", "SHIPPED")) {
            for (String id : ids) {
                Map<String, Object> r = producer.send(id, userId, type, 100, null);
                partitions.put(id, r.get("partition"));
            }
        }
        return Map.of("orders", partitions);
    }

    /** 某个订单的事件按什么顺序被消费、在哪个分区 */
    @GetMapping("/orders/{orderId}/timeline")
    public Map<String, Object> timeline(@PathVariable String orderId) {
        return Map.of("orderId", orderId,
                "partition", stats.orderPartition.getOrDefault(orderId, -1),
                "events", stats.timeline.getOrDefault(orderId, List.of()));
    }

    @GetMapping("/users/{userId}/points")
    public Map<String, Object> userPoints(@PathVariable long userId) {
        return Map.of("userId", userId, "points", points.points(userId));
    }

    @GetMapping("/stats")
    public Map<String, Object> stats() {
        return stats.snapshot();
    }

    @GetMapping("/dlt")
    public List<Map<String, Object>> deadLetters() {
        synchronized (stats.deadLetters) {
            return new ArrayList<>(stats.deadLetters);
        }
    }
}
