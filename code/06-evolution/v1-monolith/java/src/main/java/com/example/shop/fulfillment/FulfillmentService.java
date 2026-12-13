package com.example.shop.fulfillment;

import java.math.RoundingMode;
import java.sql.Timestamp;
import java.time.LocalDateTime;
import java.util.concurrent.ThreadLocalRandom;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;

import com.example.shop.order.Order;

/**
 * 支付成功之后要做的三件「附属的事」：加积分、发短信、建物流单。
 *
 * 它们有个共同点：用户付完钱，并不需要等它们做完才能看到「支付成功」。
 * v1 先老老实实同步做（简单、好懂）；6.3 节会看到，正是它们拖慢了下单链路，
 * v3 把它们改成「发一条 Kafka 消息，后台慢慢做」。
 */
@Service
public class FulfillmentService {
    private final JdbcTemplate jdbc;
    private final long smsLatencyMs;
    private final long logisticsLatencyMs;

    public FulfillmentService(JdbcTemplate jdbc,
                              @Value("${shop.sms-latency-ms}") long smsLatencyMs,
                              @Value("${shop.logistics-latency-ms}") long logisticsLatencyMs) {
        this.jdbc = jdbc;
        this.smsLatencyMs = smsLatencyMs;
        this.logisticsLatencyMs = logisticsLatencyMs;
    }

    /** 加积分：每消费 1 元送 1 积分（向下取整） */
    public int addPoints(Order o) {
        int points = o.amount().setScale(0, RoundingMode.DOWN).intValue();
        // 先尝试累加，没有这个用户的记录再插入（这种写法 H2 和 MySQL 都支持）
        if (jdbc.update("UPDATE user_points SET points = points + ? WHERE user_id = ?", points, o.userId()) == 0) {
            jdbc.update("INSERT INTO user_points (user_id, points) VALUES (?, ?)", o.userId(), points);
        }
        return points;
    }

    /** 发短信：调用短信平台（这里用 sleep 模拟一次 300 毫秒的外部调用），再记一条发送记录 */
    public void sendSms(Order o) {
        sleep(smsLatencyMs);
        jdbc.update("INSERT INTO notification (order_id, user_id, content, created_at) VALUES (?, ?, ?, ?)",
                o.id(), o.userId(), "您的订单 " + o.id() + " 已支付成功，我们会尽快发货",
                Timestamp.valueOf(LocalDateTime.now()));
    }

    /** 建物流单：调用物流公司的下单接口（模拟 500 毫秒），拿到运单号存起来 */
    public String createShipment(Order o) {
        sleep(logisticsLatencyMs);
        String trackingNo = "SF" + System.currentTimeMillis() + ThreadLocalRandom.current().nextInt(100, 999);
        jdbc.update("INSERT INTO shipment (order_id, tracking_no, created_at) VALUES (?, ?, ?)",
                o.id(), trackingNo, Timestamp.valueOf(LocalDateTime.now()));
        return trackingNo;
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
