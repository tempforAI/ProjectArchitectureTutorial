package com.example.shop.payment;

import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.example.shop.common.ApiException;
import com.example.shop.fulfillment.FulfillmentService;
import com.example.shop.order.Order;
import com.example.shop.order.OrderService;
import com.example.shop.ranking.RankingService;

@Service
public class PaymentService {
    private final OrderService orders;
    private final FulfillmentService fulfillment;
    private final RankingService ranking;

    public PaymentService(OrderService orders, FulfillmentService fulfillment, RankingService ranking) {
        this.orders = orders;
        this.fulfillment = fulfillment;
        this.ranking = ranking;
    }

    /**
     * 支付平台（微信支付、支付宝）在用户付款成功后，会回调这个方法。
     *
     * v1 的做法：在一个事务里把「改订单状态 + 加积分 + 发短信 + 建物流单」全部做完再返回。
     * 好处：简单，一个事务，出错就整体回滚。
     * 代价（6.3 节会看到）：
     *   1. 慢：两个外部调用加起来 800 毫秒，用户和支付平台都要等着；
     *   2. 事务里夹着外部调用：数据库连接被占住将近 1 秒，流量一大连接池就不够用；
     *   3. 短信已经发出去了，后面物流接口报错导致回滚，短信却收不回来，平台重试时用户会收到两条。
     */
    @Transactional
    public Map<String, Object> handleCallback(long orderId, String tradeNo, BigDecimal amount) {
        Order o = orders.find(orderId).orElseThrow(() -> new ApiException(HttpStatus.NOT_FOUND, "订单不存在"));
        if (amount == null || o.amount().compareTo(amount) != 0) {
            throw new ApiException(HttpStatus.BAD_REQUEST, "支付金额和订单金额不一致");
        }
        Map<String, Object> result = new LinkedHashMap<>();
        result.put("orderId", orderId);
        result.put("status", "PAID");

        // 幂等：支付平台没收到我们的「成功」应答时会重发回调，同一笔钱绝不能处理两次
        if (!orders.markPaid(orderId, tradeNo)) {
            result.put("duplicate", true);
            result.put("message", "重复的回调：这笔订单已经处理过了，直接返回成功");
            return result;
        }

        ranking.recordSale(o.productId(), o.quantity());        // v2 新增：热销榜 +数量

        List<Map<String, Object>> steps = new ArrayList<>();
        long t = System.nanoTime();
        int points = fulfillment.addPoints(o);
        t = step(steps, "加积分 +" + points, t);
        fulfillment.sendSms(o);
        t = step(steps, "发短信", t);
        String trackingNo = fulfillment.createShipment(o);
        step(steps, "建物流单 " + trackingNo, t);

        result.put("duplicate", false);
        result.put("steps", steps);
        return result;
    }

    private static long step(List<Map<String, Object>> steps, String name, long start) {
        long now = System.nanoTime();
        steps.add(Map.of("step", name, "costMs", (now - start) / 100_000 / 10.0));
        return now;
    }
}
