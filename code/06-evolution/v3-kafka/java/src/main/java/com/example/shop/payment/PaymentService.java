package com.example.shop.payment;

import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.function.BooleanSupplier;

import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.support.TransactionTemplate;

import com.example.shop.common.ApiException;
import com.example.shop.event.EventPublisher;
import com.example.shop.event.OrderPaidEvent;
import com.example.shop.fulfillment.FulfillmentConsumers;
import com.example.shop.order.Order;
import com.example.shop.order.OrderService;
import com.example.shop.ranking.RankingService;

@Service
public class PaymentService {
    private final OrderService orders;
    private final RankingService ranking;
    private final EventPublisher publisher;
    private final FulfillmentConsumers consumers;
    private final TransactionTemplate tx;

    public PaymentService(OrderService orders, RankingService ranking, EventPublisher publisher,
                          FulfillmentConsumers consumers, TransactionTemplate tx) {
        this.orders = orders;
        this.ranking = ranking;
        this.publisher = publisher;
        this.consumers = consumers;
        this.tx = tx;
    }

    /**
     * 支付回调。v3 的主流程只做「必须马上做」的事：
     *   1. 一个很短的事务：把订单改成已支付（幂等）；
     *   2. 热销榜 +数量（Redis，微秒级）；
     *   3. 发一条「订单已支付」消息到 Kafka，等 Kafka 确认收到（几毫秒）；
     *   4. 立刻返回成功。积分、短信、物流由三个消费者在后台各自处理。
     *
     * 和 v1 / v2 比：外部调用不在事务里了，事务只有一条 UPDATE；
     * 物流接口慢了、挂了，支付回调完全不受影响。
     *
     * sync=true 时走老路（同步调用三个处理方法），只用来对比响应时间。
     */
    public Map<String, Object> handleCallback(long orderId, String tradeNo, BigDecimal amount, boolean sync) {
        Order o = orders.find(orderId).orElseThrow(() -> new ApiException(HttpStatus.NOT_FOUND, "订单不存在"));
        if (amount == null || o.amount().compareTo(amount) != 0) {
            throw new ApiException(HttpStatus.BAD_REQUEST, "支付金额和订单金额不一致");
        }
        Boolean first = tx.execute(s -> orders.markPaid(orderId, tradeNo));    // 事务里只有这一条 UPDATE
        if (Boolean.TRUE.equals(first)) {
            ranking.recordSale(o.productId(), o.quantity());
        }
        OrderPaidEvent ev = OrderPaidEvent.of(o);

        Map<String, Object> result = new LinkedHashMap<>();
        result.put("orderId", orderId);
        result.put("status", "PAID");
        result.put("duplicate", !Boolean.TRUE.equals(first));
        result.put("mode", sync ? "sync" : "async");
        List<Map<String, Object>> steps = new ArrayList<>();
        if (sync) {
            step(steps, "加积分", () -> consumers.handlePoints(ev));
            step(steps, "发短信", () -> consumers.handleSms(ev));
            step(steps, "建物流单", () -> consumers.handleLogistics(ev));
        } else {
            // 重复回调也再发一次：第一次可能「改了状态但消息没发出去」（比如发送时 Kafka 刚好超时）。
            // 消费者是幂等的，多发一次没有副作用；少发一次，用户就收不到货。
            step(steps, "发送「订单已支付」消息到 Kafka", () -> {
                publisher.publish(ev);
                return true;
            });
        }
        result.put("steps", steps);
        return result;
    }

    private static void step(List<Map<String, Object>> steps, String name, BooleanSupplier action) {
        long t = System.nanoTime();
        boolean done = action.getAsBoolean();
        steps.add(Map.of("step", done ? name : name + "（已处理过，跳过）", "costMs", (System.nanoTime() - t) / 100_000 / 10.0));
    }
}
