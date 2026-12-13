package com.example.cqrs;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.function.Function;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

/**
 * 命令端（写的一半）。
 *
 * 每个命令的处理套路完全一样，记住这四步就记住了事件溯源的写法：
 *   1. 从事件存储读出这个订单的全部历史事件
 *   2. 回放成当前状态（Order.replay）
 *   3. 让聚合根「决定」产生哪些新事件（规则不通过就抛异常）
 *   4. 带着版本号把新事件追加回事件存储
 *
 * 命令接口只返回「成功了没、现在第几版」，不返回列表、统计之类的查询结果，那是查询端的事。
 */
@RestController
public class OrderCommandController {
    /** 商品目录：演示用的固定数据。下单时把名字和单价「拍快照」写进事件，以后商品改价也不影响历史 */
    static final Map<Integer, Map<String, Object>> CATALOG = Map.of(
            1, Map.of("name", "机械键盘", "price", 399),
            2, Map.of("name", "无线鼠标", "price", 129),
            3, Map.of("name", "显示器", "price", 1299));

    private final EventStore store;

    public OrderCommandController(EventStore store) {
        this.store = store;
    }

    public record LineRequest(int productId, int quantity) {}
    public record PlaceOrder(String userId, List<LineRequest> items) {}
    public record PayOrder(long amount, Integer expectedVersion) {}
    public record ShipOrder(String trackingNo, Integer expectedVersion) {}
    public record CancelOrder(String reason, Integer expectedVersion) {}

    @PostMapping("/orders")
    public ResponseEntity<Map<String, Object>> place(@RequestBody PlaceOrder cmd) {
        List<Map<String, Object>> lines = new ArrayList<>();
        for (LineRequest l : cmd.items() == null ? List.<LineRequest>of() : cmd.items()) {
            Map<String, Object> p = CATALOG.get(l.productId());
            if (p == null || l.quantity() <= 0) {
                throw new ApiException(HttpStatus.UNPROCESSABLE_ENTITY, "商品 " + l.productId() + " 不存在或数量不对");
            }
            int price = (Integer) p.get("price");
            Map<String, Object> line = new LinkedHashMap<>();
            line.put("productId", l.productId());
            line.put("name", p.get("name"));
            line.put("price", price);
            line.put("quantity", l.quantity());
            line.put("subtotal", (long) price * l.quantity());
            lines.add(line);
        }
        String orderId = store.nextOrderId();
        List<NewEvent> events = Order.empty(orderId).place(cmd.userId(), lines);
        List<StoredEvent> saved = store.append(orderId, 0, events);
        return ResponseEntity.status(HttpStatus.CREATED).body(result(orderId, saved));
    }

    @PostMapping("/orders/{id}/pay")
    public Map<String, Object> pay(@PathVariable String id, @RequestBody PayOrder cmd) {
        return handle(id, cmd.expectedVersion(), o -> o.pay(cmd.amount()));
    }

    @PostMapping("/orders/{id}/ship")
    public Map<String, Object> ship(@PathVariable String id, @RequestBody ShipOrder cmd) {
        return handle(id, cmd.expectedVersion(), o -> {
            if (cmd.trackingNo() == null || cmd.trackingNo().isBlank()) {
                throw new ApiException(HttpStatus.UNPROCESSABLE_ENTITY, "发货要填快递单号");
            }
            return o.ship(cmd.trackingNo());
        });
    }

    @PostMapping("/orders/{id}/cancel")
    public Map<String, Object> cancel(@PathVariable String id, @RequestBody CancelOrder cmd) {
        return handle(id, cmd.expectedVersion(), o -> o.cancel(cmd.reason() == null ? "用户取消" : cmd.reason()));
    }

    /** 四步套路：读历史 → 回放 → 决定 → 带版本号追加 */
    private Map<String, Object> handle(String id, Integer expectedVersion, Function<Order, List<NewEvent>> decide) {
        List<StoredEvent> history = store.load(id);
        if (history.isEmpty()) {
            throw new ApiException(HttpStatus.NOT_FOUND, "订单 " + id + " 不存在");
        }
        Order order = Order.replay(id, history);
        // 调用方没带版本号，就用刚读到的版本；带了，就用调用方「以为」的版本，旧了会被拒绝
        int expected = expectedVersion != null ? expectedVersion : order.version();
        List<NewEvent> events = decide.apply(order);
        List<StoredEvent> saved = store.append(id, expected, events);
        return result(id, saved);
    }

    private Map<String, Object> result(String id, List<StoredEvent> saved) {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("orderId", id);
        m.put("version", saved.get(saved.size() - 1).version());
        m.put("events", saved.stream().map(StoredEvent::type).toList());
        return m;
    }

    // ------------------------------------------------------------------ 事件溯源独有的两个能力

    /** 看一个订单的完整历史：每一步是什么、什么时候发生的 */
    @GetMapping("/orders/{id}/history")
    public List<StoredEvent> history(@PathVariable String id) {
        List<StoredEvent> history = store.load(id);
        if (history.isEmpty()) {
            throw new ApiException(HttpStatus.NOT_FOUND, "订单 " + id + " 不存在");
        }
        return history;
    }

    /**
     * 「时光机」：只回放前 version 个事件，得到订单在那个时刻的样子。
     * 不带 version 就是当前状态。这是直接从事件算出来的，不经过读模型，所以永远是最新、最准的。
     */
    @GetMapping("/orders/{id}/state")
    public Map<String, Object> state(@PathVariable String id, @RequestParam(required = false) Integer version) {
        List<StoredEvent> history = store.load(id);
        if (history.isEmpty()) {
            throw new ApiException(HttpStatus.NOT_FOUND, "订单 " + id + " 不存在");
        }
        int upTo = version == null ? history.size() : Math.max(0, Math.min(version, history.size()));
        return Order.replay(id, history.subList(0, upTo)).toView();
    }
}
