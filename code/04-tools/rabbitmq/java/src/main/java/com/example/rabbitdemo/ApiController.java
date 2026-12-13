package com.example.rabbitdemo;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.web.bind.annotation.*;

import java.util.*;
import java.util.concurrent.atomic.AtomicLong;

@RestController
public class ApiController {

    private final Publisher publisher;
    private final Names n;
    private final Store store;
    private final ObjectMapper json;
    private final AtomicLong seq = new AtomicLong(System.currentTimeMillis() % 100000 * 100);

    public ApiController(Publisher publisher, Names n, Store store, ObjectMapper json) {
        this.publisher = publisher;
        this.n = n;
        this.store = store;
        this.json = json;
    }

    /** 一次发出 7 条消息到三种交换机，然后用 GET /received 看它们各自被路由到了哪些队列 */
    @PostMapping("/demo/routing")
    public List<Map<String, Object>> routing() {
        store.received.clear();
        List<Map<String, Object>> sent = new ArrayList<>();
        sent.add(pub(n.fanoutEx(), "", "订单 O1 已支付，通知用户"));
        sent.add(pub(n.directEx(), "invoice", "订单 O1 开发票"));
        sent.add(pub(n.directEx(), "refund", "订单 O1 退款（没有队列绑定 refund，会被退回）"));
        for (String rk : List.of("order.paid.cn", "order.paid.us", "order.created.cn", "order.refund.jp")) {
            sent.add(pub(n.topicEx(), rk, "topic 消息 " + rk));
        }
        return sent;
    }

    private Map<String, Object> pub(String ex, String rk, String body) {
        Publisher.Result r = publisher.send(ex, rk, body);
        return Map.of("exchange", ex, "routingKey", rk, "confirmed", r.confirmed(), "routed", r.routed());
    }

    @GetMapping("/received")
    public Map<String, List<String>> received() {
        Map<String, List<String>> m = new TreeMap<>();
        for (String q : n.routingQueues()) m.put(q, List.copyOf(store.received.getOrDefault(q, List.of())));
        return m;
    }

    public record PointsReq(long userId, long amount, boolean poison) {}

    /** 给积分队列发一条消息；poison = true 时消费者会处理失败 */
    @PostMapping("/points")
    public Map<String, Object> addPoints(@RequestBody PointsReq req) throws Exception {
        Publisher.Result r = publisher.send(n.directEx(), "points", json.writeValueAsString(req));
        return Map.of("confirmed", r.confirmed(), "routed", r.routed());
    }

    @GetMapping("/points/{userId}")
    public Map<String, Object> points(@PathVariable long userId) {
        return Map.of("userId", userId, "points", store.points.getOrDefault(userId, 0L));
    }

    @GetMapping("/dead")
    public List<Map<String, Object>> dead() {
        synchronized (store.dead) {
            return new ArrayList<>(store.dead);
        }
    }

    /** 下单：订单状态为 UNPAID，同时往延迟队列发一条「到点检查」的消息 */
    @PostMapping("/orders")
    public Map<String, Object> createOrder() {
        String orderId = "O" + seq.incrementAndGet();
        store.orders.put(orderId, "UNPAID");
        store.orderCreatedAt.put(orderId, System.currentTimeMillis());
        publisher.send(n.delayEx(), "order", orderId);
        return Map.of("orderId", orderId, "status", "UNPAID");
    }

    @PostMapping("/orders/{orderId}/pay")
    public Map<String, Object> pay(@PathVariable String orderId) {
        boolean ok = store.orders.replace(orderId, "UNPAID", "PAID");
        return Map.of("orderId", orderId, "paid", ok, "status", store.orders.getOrDefault(orderId, "NOT_FOUND"));
    }

    @GetMapping("/orders/{orderId}")
    public Map<String, Object> order(@PathVariable String orderId) {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("orderId", orderId);
        m.put("status", store.orders.getOrDefault(orderId, "NOT_FOUND"));
        m.put("closedAfterMs", store.orderClosedAfterMs.get(orderId));
        return m;
    }
}
