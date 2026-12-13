package com.example.order.fulfillment;

import java.math.RoundingMode;
import java.sql.Timestamp;
import java.time.LocalDateTime;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.atomic.AtomicBoolean;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;

import com.example.order.event.OrderPaidEvent;

/**
 * 支付成功之后要做的三件「附属的事」：加积分、发短信、建物流单。
 *
 * v3：它们不再由支付回调直接调用，而是由三个 Kafka 消费者（FulfillmentConsumers）
 * 收到「订单已支付」事件后各自调用。参数也从 Order 换成了事件 OrderPaidEvent：
 * 消费者只依赖事件里的数据，不需要再回头查订单表。
 */
@Service
public class FulfillmentService {
    private final JdbcTemplate jdbc;
    private final long smsLatencyMs;
    private final long logisticsLatencyMs;
    private final AtomicBoolean logisticsUp = new AtomicBoolean(true);   // 演示用：模拟物流公司接口挂掉

    public FulfillmentService(JdbcTemplate jdbc,
                              @Value("${shop.sms-latency-ms}") long smsLatencyMs,
                              @Value("${shop.logistics-latency-ms}") long logisticsLatencyMs) {
        this.jdbc = jdbc;
        this.smsLatencyMs = smsLatencyMs;
        this.logisticsLatencyMs = logisticsLatencyMs;
    }

    /** 加积分：每消费 1 元送 1 积分（向下取整） */
    public int addPoints(OrderPaidEvent o) {
        int points = o.amount().setScale(0, RoundingMode.DOWN).intValue();
        // 先尝试累加，没有这个用户的记录再插入（这种写法 H2 和 MySQL 都支持）
        if (jdbc.update("UPDATE user_points SET points = points + ? WHERE user_id = ?", points, o.userId()) == 0) {
            jdbc.update("INSERT INTO user_points (user_id, points) VALUES (?, ?)", o.userId(), points);
        }
        return points;
    }

    // v3：每件事拆成「调外部接口」和「写数据库」两半。外部调用放在数据库事务外面，
    // 不然一次 500 毫秒的调用会把数据库连接和锁占住 500 毫秒（v1 支付回调的老毛病）。

    /** 调用短信平台（这里用 sleep 模拟一次 300 毫秒的外部调用） */
    public void callSmsPlatform(OrderPaidEvent o) {
        sleep(smsLatencyMs);
    }

    /** 记一条短信发送记录 */
    public void recordSms(OrderPaidEvent o) {
        jdbc.update("INSERT INTO notification (order_id, user_id, content, created_at) VALUES (?, ?, ?, ?)",
                o.orderId(), o.userId(), "您的订单 " + o.orderId() + " 已支付成功，我们会尽快发货",
                Timestamp.valueOf(LocalDateTime.now()));
    }

    /** 调用物流公司的下单接口（模拟 500 毫秒），返回运单号。演示「接口挂了」时抛异常 */
    public String callLogisticsCompany(OrderPaidEvent o) {
        sleep(logisticsLatencyMs);
        if (!logisticsUp.get()) {
            throw new IllegalStateException("物流公司接口超时");
        }
        return "SF" + System.currentTimeMillis() + ThreadLocalRandom.current().nextInt(100, 999);
    }

    /** 把运单号存起来 */
    public void recordShipment(OrderPaidEvent o, String trackingNo) {
        jdbc.update("INSERT INTO shipment (order_id, tracking_no, created_at) VALUES (?, ?, ?)",
                o.orderId(), trackingNo, Timestamp.valueOf(LocalDateTime.now()));
    }

    public void setLogisticsUp(boolean up) {
        logisticsUp.set(up);
    }

    public boolean isLogisticsUp() {
        return logisticsUp.get();
    }

    public int pointsOf(long userId) {
        Integer p = jdbc.query("SELECT points FROM user_points WHERE user_id = ?",
                rs -> rs.next() ? rs.getInt(1) : 0, userId);
        return p == null ? 0 : p;
    }

    public int smsCountOf(long orderId) {
        Integer n = jdbc.queryForObject("SELECT COUNT(*) FROM notification WHERE order_id = ?", Integer.class, orderId);
        return n == null ? 0 : n;
    }

    public String trackingNoOf(long orderId) {
        return jdbc.query("SELECT tracking_no FROM shipment WHERE order_id = ?",
                rs -> rs.next() ? rs.getString(1) : null, orderId);
    }

    private static void sleep(long ms) {
        try {
            Thread.sleep(ms);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }
}
