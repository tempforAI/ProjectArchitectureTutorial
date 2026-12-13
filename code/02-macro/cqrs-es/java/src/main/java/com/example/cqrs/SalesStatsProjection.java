package com.example.cqrs;

import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import org.springframework.stereotype.Component;

/**
 * 读模型二：销售统计（给运营后台看板用）。
 *
 * 和订单列表吃的是同一条事件流，但「记账」方式完全不同：
 * 只关心钱和销量，不关心单个订单长什么样。
 * 这就是 CQRS 的好处：每种查询有自己的模型，谁也不用迁就谁。
 */
@Component
public class SalesStatsProjection implements Projection {
    private long paidOrders;
    private long cancelledOrders;
    private long revenue;
    private long refunded;
    private final Map<String, Long> soldByProduct = new HashMap<>();
    // 只是投影内部的「草稿」：付款事件里没有商品明细，要从下单事件里记下来
    private final Map<String, List<Map<String, Object>>> itemsByOrder = new HashMap<>();

    @Override
    public String name() {
        return "sales-stats";
    }

    @Override
    public synchronized void reset() {
        paidOrders = cancelledOrders = revenue = refunded = 0;
        soldByProduct.clear();
        itemsByOrder.clear();
    }

    @Override
    @SuppressWarnings("unchecked")
    public synchronized void apply(StoredEvent e) {
        switch (e.type()) {
            case "OrderPlaced" -> itemsByOrder.put(e.orderId(), (List<Map<String, Object>>) e.data().get("items"));
            case "OrderPaid" -> {
                paidOrders++;
                revenue += ((Number) e.data().get("amount")).longValue();
                addSold(e.orderId(), 1);
            }
            case "OrderCancelled" -> {
                cancelledOrders++;
                long refund = ((Number) e.data().get("refund")).longValue();
                if (refund > 0) {
                    // 付过款又取消：钱退回去，销量也减回去
                    paidOrders--;
                    revenue -= refund;
                    refunded += refund;
                    addSold(e.orderId(), -1);
                }
            }
            default -> { }
        }
    }

    private void addSold(String orderId, int sign) {
        for (Map<String, Object> i : itemsByOrder.getOrDefault(orderId, List.of())) {
            soldByProduct.merge((String) i.get("name"), sign * ((Number) i.get("quantity")).longValue(), Long::sum);
        }
    }

    public synchronized Map<String, Object> view() {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("paidOrders", paidOrders);
        m.put("cancelledOrders", cancelledOrders);
        m.put("revenue", revenue);
        m.put("refunded", refunded);
        Map<String, Long> top = new LinkedHashMap<>();
        soldByProduct.entrySet().stream()
                .filter(en -> en.getValue() > 0)
                .sorted(Map.Entry.<String, Long>comparingByValue().reversed().thenComparing(Map.Entry.comparingByKey()))
                .forEach(en -> top.put(en.getKey(), en.getValue()));
        m.put("soldByProduct", top);
        return m;
    }
}
