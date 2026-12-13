package com.example.idempotency;

import com.example.idempotency.Dtos.OrderRequest;
import com.example.idempotency.Dtos.PointsMessage;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.util.LinkedHashMap;
import java.util.Map;

/** 所有 HTTP 接口。路径、参数、返回字段和 Python 版完全一样 */
@RestController
public class ApiController {
    private final OrderService orders;
    private final TokenService tokens;
    private final PointsConsumer consumer;
    private final SchemaInitializer schema;

    public ApiController(OrderService orders, TokenService tokens, PointsConsumer consumer, SchemaInitializer schema) {
        this.orders = orders;
        this.tokens = tokens;
        this.consumer = consumer;
        this.schema = schema;
    }

    // ---------------- 1. 幂等键 + 唯一索引 ----------------
    @PostMapping("/orders/naive")
    public Map<String, Object> createNaive(@RequestHeader("Idempotency-Key") String key, @RequestBody OrderRequest req) {
        var r = orders.createOrderNaive(key, req);
        return map("orderId", r.orderId(), "duplicate", r.duplicate(),
                "message", r.duplicate() ? "查到已经下过单了" : "下单成功（没做幂等）");
    }

    @PostMapping("/orders")
    public ResponseEntity<Map<String, Object>> create(@RequestHeader("Idempotency-Key") String key,
                                                      @RequestBody OrderRequest req) {
        var r = orders.createOrder(key, req);
        if (r.duplicate()) {
            return ResponseEntity.ok(map("orderId", r.orderId(), "duplicate", true,
                    "message", "重复请求：返回第一次的结果，没有重复下单"));
        }
        return ResponseEntity.status(201).body(map("orderId", r.orderId(), "duplicate", false, "message", "下单成功"));
    }

    @GetMapping("/orders/count")
    public Map<String, Object> count() {
        return orders.count();
    }

    // ---------------- 2. Token 机制 ----------------
    @PostMapping("/tokens")
    public Map<String, Object> issueToken() {
        return map("token", tokens.issue());
    }

    @PostMapping("/orders/submit")
    public ResponseEntity<Map<String, Object>> submit(@RequestHeader("X-Order-Token") String token,
                                                      @RequestBody OrderRequest req) {
        if (!tokens.consume(token)) {
            return ResponseEntity.status(409).body(map("message", "重复提交或令牌已过期，请刷新页面重试"));
        }
        long id = orders.createOrderWithoutKey(req);
        return ResponseEntity.status(201).body(map("orderId", id, "message", "下单成功"));
    }

    // ---------------- 3. 状态机 ----------------
    @PostMapping("/orders/{id}/pay")
    public ResponseEntity<Map<String, Object>> pay(@PathVariable long id) {
        if (orders.status(id).isEmpty()) return notFound();
        OrderService.sleep(50);   // 模拟校验支付结果
        if (orders.transit(id, "CREATED", "PAID")) {
            // 只有真正改了状态的这一次，才去做后续动作：发货通知、加积分……
            return ResponseEntity.ok(map("orderId", id, "status", "PAID", "firstTime", true, "message", "支付成功"));
        }
        String status = orders.status(id).orElseThrow();
        if (status.equals("PAID")) {
            return ResponseEntity.ok(map("orderId", id, "status", "PAID", "firstTime", false,
                    "message", "这个订单已经支付过了，直接返回成功（幂等）"));
        }
        return ResponseEntity.status(409).body(map("orderId", id, "status", status,
                "message", "订单状态是 " + status + "，不能支付"));
    }

    @PostMapping("/orders/{id}/cancel")
    public ResponseEntity<Map<String, Object>> cancel(@PathVariable long id) {
        if (orders.status(id).isEmpty()) return notFound();
        boolean changed = orders.transit(id, "CREATED", "CANCELLED");
        String status = orders.status(id).orElseThrow();
        if (changed || status.equals("CANCELLED")) {
            return ResponseEntity.ok(map("orderId", id, "status", "CANCELLED", "message", "订单已取消"));
        }
        return ResponseEntity.status(409).body(map("orderId", id, "status", status,
                "message", "订单状态是 " + status + "，不能取消"));
    }

    // ---------------- 4. 消息消费去重 ----------------
    @PostMapping("/mq/points")
    public Map<String, Object> consume(@RequestBody PointsMessage msg,
                                       @RequestParam(defaultValue = "true") boolean dedup) {
        if (!dedup) {
            consumer.consumeWithoutDedup(msg);
            return map("processed", true, "totalPoints", consumer.pointsOf(msg.userId()),
                    "message", "没做去重，积分又加了一次");
        }
        try {
            consumer.consumeWithDedup(msg);
        } catch (DuplicateKeyException e) {
            return map("processed", false, "totalPoints", consumer.pointsOf(msg.userId()),
                    "message", "这条消息已经处理过了，跳过（但要正常确认，不然会一直重投）");
        }
        return map("processed", true, "totalPoints", consumer.pointsOf(msg.userId()), "message", "积分已增加");
    }

    @GetMapping("/users/{id}/points")
    public Map<String, Object> points(@PathVariable long id) {
        return map("userId", id, "points", consumer.pointsOf(id));
    }

    @PostMapping("/reset")
    public Map<String, Object> reset() {
        schema.init();
        tokens.clear();
        return map("message", "已清空");
    }

    private static ResponseEntity<Map<String, Object>> notFound() {
        return ResponseEntity.status(404).body(map("detail", "订单不存在"));
    }

    /** 按顺序组装返回的 JSON（Map.of 不保证顺序） */
    private static Map<String, Object> map(Object... kv) {
        Map<String, Object> m = new LinkedHashMap<>();
        for (int i = 0; i < kv.length; i += 2) m.put((String) kv[i], kv[i + 1]);
        return m;
    }
}
