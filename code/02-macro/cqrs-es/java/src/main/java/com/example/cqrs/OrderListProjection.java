package com.example.cqrs;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

import org.springframework.stereotype.Component;

/**
 * 读模型一：订单列表（给「我的订单」页面用）。
 *
 * 它是一张「已经算好」的表：每个订单一行，状态、金额、商品件数都直接存着。
 * 查询时不用回放事件，也不用关联任何表，直接拿。
 * 真实项目里这张表通常放在 MySQL、Elasticsearch 或 Redis 里，这里用内存 Map 代替。
 */
@Component
public class OrderListProjection implements Projection {
    private final Map<String, Map<String, Object>> rows = new ConcurrentHashMap<>();

    @Override
    public String name() {
        return "order-list";
    }

    @Override
    public void reset() {
        rows.clear();
    }

    @Override
    @SuppressWarnings("unchecked")
    public void apply(StoredEvent e) {
        if (e.type().equals("OrderPlaced")) {
            List<Map<String, Object>> items = (List<Map<String, Object>>) e.data().get("items");
            Map<String, Object> row = new LinkedHashMap<>();
            row.put("orderId", e.orderId());
            row.put("userId", e.data().get("userId"));
            row.put("status", "PLACED");
            row.put("total", e.data().get("total"));
            row.put("itemCount", items.stream().mapToInt(i -> ((Number) i.get("quantity")).intValue()).sum());
            row.put("summary", String.join("、", items.stream().map(i -> (String) i.get("name")).toList()));
            row.put("updatedAt", e.occurredAt());
            rows.put(e.orderId(), row);
            return;
        }
        Map<String, Object> row = rows.get(e.orderId());
        if (row == null) {
            return;
        }
        switch (e.type()) {
            case "OrderPaid" -> row.put("status", "PAID");
            case "OrderShipped" -> {
                row.put("status", "SHIPPED");
                row.put("trackingNo", e.data().get("trackingNo"));
            }
            case "OrderCancelled" -> row.put("status", "CANCELLED");
            default -> { }
        }
        row.put("updatedAt", e.occurredAt());
    }

    public List<Map<String, Object>> list(String userId, String status) {
        List<Map<String, Object>> out = new ArrayList<>();
        for (Map<String, Object> r : rows.values()) {
            if (userId != null && !userId.equals(r.get("userId"))) continue;
            if (status != null && !status.equals(r.get("status"))) continue;
            out.add(r);
        }
        out.sort(Comparator.comparing(r -> (String) r.get("orderId")));
        return out;
    }

    public Map<String, Object> get(String orderId) {
        return rows.get(orderId);
    }

    public int size() {
        return rows.size();
    }
}
