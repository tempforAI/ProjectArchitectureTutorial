package com.example.idempotency;

import com.example.idempotency.Dtos.PointsMessage;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.List;

/**
 * 4. 消息消费去重：模拟消费「下单成功，给用户加积分」这条消息。
 * Kafka / RocketMQ 都是「至少投递一次」，同一条消息可能来好几次。
 */
@Service
public class PointsConsumer {
    private final JdbcTemplate jdbc;

    public PointsConsumer(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    /**
     * 去重版：「记录消息 id」和「加积分」在同一个事务里。
     * 如果消息处理过，插入消费记录时主键冲突，抛出 DuplicateKeyException，整个事务回滚，积分不会多加。
     */
    @Transactional
    public void consumeWithDedup(PointsMessage msg) {
        jdbc.update("INSERT INTO consumed_message(message_id) VALUES (?)", msg.messageId());
        addPoints(msg.userId(), msg.points());
    }

    /** 不去重版：用来对比 */
    public void consumeWithoutDedup(PointsMessage msg) {
        addPoints(msg.userId(), msg.points());
    }

    private void addPoints(long userId, long points) {
        int updated = jdbc.update("UPDATE user_points SET points = points + ? WHERE user_id = ?", points, userId);
        if (updated == 0) {
            jdbc.update("INSERT INTO user_points(user_id, points) VALUES (?, ?)", userId, points);
        }
    }

    public long pointsOf(long userId) {
        List<Long> p = jdbc.queryForList("SELECT points FROM user_points WHERE user_id = ?", Long.class, userId);
        return p.isEmpty() ? 0 : p.get(0);
    }
}
