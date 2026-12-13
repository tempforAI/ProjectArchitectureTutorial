package com.example.dtx;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

import java.util.concurrent.atomic.AtomicInteger;

/**
 * 积分服务这一侧：消费「订单已创建」消息，用 eventId 去重（5.3 的消费记录表）。
 * 消费记录和加积分在积分服务自己的库里，放进同一个本地事务。
 */
@Component
public class PointsConsumer {
    private final Dbs dbs;
    private final ObjectMapper json = new ObjectMapper();
    private final AtomicInteger duplicatesSkipped = new AtomicInteger();

    public PointsConsumer(Dbs dbs) {
        this.dbs = dbs;
    }

    @KafkaListener(topics = OutboxService.TOPIC)
    public void onOrderCreated(String message) throws Exception {
        JsonNode e = json.readTree(message);
        try {
            dbs.points.tx().executeWithoutResult(status -> {
                dbs.points.jdbc().update("INSERT INTO consumed_message(message_id) VALUES (?)", e.get("eventId").asText());
                long userId = e.get("userId").asLong();
                int points = e.get("points").asInt();
                int n = dbs.points.jdbc().update("UPDATE user_points SET points = points + ? WHERE user_id = ?", points, userId);
                if (n == 0) dbs.points.jdbc().update("INSERT INTO user_points(user_id, points) VALUES (?, ?)", userId, points);
            });
        } catch (DuplicateKeyException dup) {
            // 重复消息：事务已回滚，积分没多加。正常返回，让位点照常提交，不然会一直重投
            duplicatesSkipped.incrementAndGet();
        }
    }

    public int duplicatesSkipped() {
        return duplicatesSkipped.get();
    }

    public void reset() {
        duplicatesSkipped.set(0);
    }
}
