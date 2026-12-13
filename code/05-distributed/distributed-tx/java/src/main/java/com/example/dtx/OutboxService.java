package com.example.dtx;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.apache.kafka.clients.admin.NewTopic;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.kafka.config.TopicBuilder;
import org.springframework.jdbc.support.GeneratedKeyHolder;
import org.springframework.jdbc.support.KeyHolder;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Service;

import java.sql.PreparedStatement;
import java.sql.Statement;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

/**
 * 方案一：本地消息表（Transactional Outbox）+ 消息投递
 *
 * 场景：下单成功后，积分服务要给用户加积分（1 元 = 1 积分）。订单库和积分库是两个库。
 *  - 反面教材 createOrderNaive：先提交订单，再直接发 Kafka。发消息失败，订单在、积分永远不加。
 *  - 正确做法 createOrderOutbox：订单和「待发消息」写进同一个库、同一个本地事务；
 *    后台投递任务 relay() 把待发消息发到 Kafka，发成功再标记 SENT，失败就下一轮重试。
 *  - 积分服务消费时用 eventId 去重（PointsConsumer），因为投递任务可能重复发。
 */
@Service
public class OutboxService {
    /** Java 版和 Python 版可能连同一个 Kafka，各用各的 topic，免得互相消费对方的消息 */
    public static final String TOPIC = "java.order-created";

    public static class SendFailed extends RuntimeException {
        public SendFailed(String m) {
            super(m);
        }
    }

    @Configuration
    static class TopicConfig {
        @Bean
        NewTopic orderCreatedTopic() {      // 启动时自动创建 topic
            return TopicBuilder.name(TOPIC).partitions(3).replicas(1).build();
        }
    }

    private final Dbs dbs;
    private final KafkaTemplate<String, String> kafka;
    private final ObjectMapper json = new ObjectMapper();

    /** 投递任务的「故障开关」：ok 正常 / fail 发送失败（比如 Kafka 挂了）/ duplicate 发出去了但没来得及标记 */
    private volatile String relayMode = "ok";

    public OutboxService(Dbs dbs, KafkaTemplate<String, String> kafka) {
        this.dbs = dbs;
        this.kafka = kafka;
    }

    // ---------------------------------------------------------------------------
    // 订单服务这一侧
    // ---------------------------------------------------------------------------

    /** ❌ 先提交订单，再直接发消息。两步之间没有任何保证 */
    public Map<String, Object> createOrderNaive(long userId, int amount, boolean failSend) throws Exception {
        long orderId = insertOrder(userId, amount, "naive");      // 自动提交：订单已经落库了
        String event = event(UUID.randomUUID().toString().replace("-", ""), orderId, userId, amount);
        if (failSend) {
            // 模拟：Kafka 刚好不可用 / 网络抖动 / 进程在这一行被 kill。订单已经提交，消息却没发出去
            throw new SendFailed("订单 " + orderId + " 已提交，但消息发送失败：积分永远不会加了");
        }
        kafka.send(TOPIC, String.valueOf(orderId), event).get(5, TimeUnit.SECONDS);
        return Map.of("orderId", orderId, "message", "下单成功，消息已直接发送");
    }

    /** ✅ 订单 + 待发消息，同一个本地事务。不碰 Kafka，所以 Kafka 挂了也不影响下单 */
    public Map<String, Object> createOrderOutbox(long userId, int amount) {
        String eventId = UUID.randomUUID().toString().replace("-", "");
        long orderId = dbs.order.tx().execute(status -> {
            long id = insertOrder(userId, amount, "outbox");
            dbs.order.jdbc().update("INSERT INTO outbox(event_id, topic, payload) VALUES (?, ?, ?)",
                    eventId, TOPIC, event(eventId, id, userId, amount));
            return id;                      // 回调正常返回就提交：订单和消息要么都在，要么都不在
        });
        return Map.of("orderId", orderId, "eventId", eventId, "message", "下单成功，消息已写入本地消息表，等待投递");
    }

    private long insertOrder(long userId, int amount, String kind) {
        KeyHolder kh = new GeneratedKeyHolder();
        dbs.order.jdbc().update(con -> {
            PreparedStatement ps = con.prepareStatement(
                    "INSERT INTO orders(user_id, amount, status, kind) VALUES (?, ?, 'CREATED', ?)",
                    Statement.RETURN_GENERATED_KEYS);
            ps.setLong(1, userId);
            ps.setInt(2, amount);
            ps.setString(3, kind);
            return ps;
        }, kh);
        return kh.getKey().longValue();
    }

    private String event(String eventId, long orderId, long userId, int points) {
        try {
            var m = new LinkedHashMap<String, Object>();
            m.put("eventId", eventId);
            m.put("orderId", orderId);
            m.put("userId", userId);
            m.put("points", points);
            return json.writeValueAsString(m);
        } catch (Exception e) {
            throw new IllegalStateException(e);
        }
    }

    // ---------------------------------------------------------------------------
    // 投递任务：每 500 毫秒一轮
    // ---------------------------------------------------------------------------

    @Scheduled(fixedDelay = 500)
    public synchronized void relay() {
        List<Map<String, Object>> rows = dbs.order.jdbc().queryForList(
                "SELECT event_id, topic, payload FROM outbox WHERE status = 'NEW' ORDER BY id LIMIT 100");
        if (rows.isEmpty()) return;
        String mode = relayMode;
        for (Map<String, Object> row : rows) {
            String eventId = (String) row.get("EVENT_ID");
            String payload = (String) row.get("PAYLOAD");
            try {
                if (mode.equals("fail")) throw new SendFailed("Kafka 不可用");
                // key 用订单号：同一个订单的消息进同一个分区，保证顺序
                String key = String.valueOf(json.readTree(payload).get("orderId").asLong());
                kafka.send((String) row.get("TOPIC"), key, payload).get(5, TimeUnit.SECONDS);
            } catch (Exception e) {
                dbs.order.jdbc().update("UPDATE outbox SET retries = retries + 1 WHERE event_id = ?", eventId);
                continue;                    // 留着 NEW，下一轮再试
            }
            if (mode.equals("duplicate")) continue;   // 模拟：消息发出去了，进程在标记 SENT 之前挂了。下一轮会再发一次
            dbs.order.jdbc().update("UPDATE outbox SET status = 'SENT' WHERE event_id = ?", eventId);
        }
        if (mode.equals("duplicate")) relayMode = "ok";   // 只「挂」一次，重启后恢复正常
    }

    public void setRelayMode(String mode) {
        relayMode = mode;
    }

    public Map<String, Object> state(PointsConsumer consumer) {
        var m = new LinkedHashMap<String, Object>();
        m.put("orders", Dbs.one(dbs.order, "SELECT COUNT(*) FROM orders WHERE kind IN ('naive', 'outbox')"));
        m.put("outboxNew", Dbs.one(dbs.order, "SELECT COUNT(*) FROM outbox WHERE status = 'NEW'"));
        m.put("outboxSent", Dbs.one(dbs.order, "SELECT COUNT(*) FROM outbox WHERE status = 'SENT'"));
        m.put("maxRetries", Dbs.one(dbs.order, "SELECT COALESCE(MAX(retries), 0) FROM outbox"));
        m.put("points", Dbs.one(dbs.points, "SELECT COALESCE(SUM(points), 0) FROM user_points"));
        m.put("consumedMessages", Dbs.one(dbs.points, "SELECT COUNT(*) FROM consumed_message"));
        m.put("duplicatesSkipped", consumer.duplicatesSkipped());
        m.put("relayMode", relayMode);
        return m;
    }
}
