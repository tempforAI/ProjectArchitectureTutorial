package com.example.cqrs;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import org.springframework.http.HttpStatus;

/**
 * 订单聚合根（写模型）。
 *
 * 它有两类方法，一定要分清：
 *   决定（place / pay / ship / cancel）：检查业务规则，规则通过就「返回」要产生的事件，自己不改状态。
 *   应用（apply）：把一个已经发生的事件套到自己身上，只改状态，不做任何检查。
 *
 * 为什么 apply 不做检查？因为事件是已经发生的事实，回放历史时不能因为「今天的规则变了」就拒绝昨天的事实。
 *
 * 注意：写模型里没有「按用户查订单」「统计销售额」这些查询需求，它只关心「这个命令能不能执行」。
 */
public class Order {
    public enum Status { NEW, PLACED, PAID, SHIPPED, CANCELLED }

    private final String id;
    private Status status = Status.NEW;
    private String userId;
    private long total;
    private List<Map<String, Object>> items = List.of();
    private int version;

    private Order(String id) {
        this.id = id;
    }

    /** 事件溯源的核心：拿到一串历史事件，从空白状态开始一个个 apply，就得到当前状态 */
    public static Order replay(String id, List<StoredEvent> history) {
        Order o = new Order(id);
        history.forEach(o::apply);
        return o;
    }

    public static Order empty(String id) {
        return new Order(id);
    }

    // ------------------------------------------------------------------ 决定

    public List<NewEvent> place(String userId, List<Map<String, Object>> lines) {
        if (status != Status.NEW) {
            throw new ApiException(HttpStatus.CONFLICT, "订单已存在");
        }
        if (lines.isEmpty()) {
            throw new ApiException(HttpStatus.UNPROCESSABLE_ENTITY, "订单里至少要有一件商品");
        }
        long sum = lines.stream().mapToLong(l -> ((Number) l.get("subtotal")).longValue()).sum();
        Map<String, Object> data = new LinkedHashMap<>();
        data.put("userId", userId);
        data.put("items", lines);
        data.put("total", sum);
        return List.of(new NewEvent("OrderPlaced", data));
    }

    public List<NewEvent> pay(long amount) {
        if (status != Status.PLACED) {
            throw new ApiException(HttpStatus.UNPROCESSABLE_ENTITY, "当前状态是 " + status + "，只有 PLACED 的订单能付款");
        }
        if (amount != total) {
            throw new ApiException(HttpStatus.UNPROCESSABLE_ENTITY, "付款金额 " + amount + " 和订单金额 " + total + " 不一致");
        }
        return List.of(new NewEvent("OrderPaid", Map.of("amount", amount)));
    }

    public List<NewEvent> ship(String trackingNo) {
        if (status != Status.PAID) {
            throw new ApiException(HttpStatus.UNPROCESSABLE_ENTITY, "当前状态是 " + status + "，只有已付款的订单能发货");
        }
        return List.of(new NewEvent("OrderShipped", Map.of("trackingNo", trackingNo)));
    }

    public List<NewEvent> cancel(String reason) {
        if (status != Status.PLACED && status != Status.PAID) {
            throw new ApiException(HttpStatus.UNPROCESSABLE_ENTITY, "当前状态是 " + status + "，不能取消");
        }
        // 已付款的订单取消时要退款：退款金额也写进事件，读模型不用再去猜
        long refund = status == Status.PAID ? total : 0;
        return List.of(new NewEvent("OrderCancelled", Map.of("reason", reason, "refund", refund)));
    }

    // ------------------------------------------------------------------ 应用

    @SuppressWarnings("unchecked")
    public void apply(StoredEvent e) {
        switch (e.type()) {
            case "OrderPlaced" -> {
                status = Status.PLACED;
                userId = (String) e.data().get("userId");
                total = ((Number) e.data().get("total")).longValue();
                items = new ArrayList<>((List<Map<String, Object>>) e.data().get("items"));
            }
            case "OrderPaid" -> status = Status.PAID;
            case "OrderShipped" -> status = Status.SHIPPED;
            case "OrderCancelled" -> status = Status.CANCELLED;
            default -> {
                // 不认识的事件类型直接跳过：老代码读到新事件时不会崩
            }
        }
        version = e.version();
    }

    public int version() {
        return version;
    }

    public boolean exists() {
        return status != Status.NEW;
    }

    public Map<String, Object> toView() {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("orderId", id);
        m.put("status", status.name());
        m.put("userId", userId);
        m.put("total", total);
        m.put("items", items);
        m.put("version", version);
        return m;
    }
}
