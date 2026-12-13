package com.example.events;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

import java.util.LinkedHashMap;
import java.util.Map;
import java.util.TreeMap;
import java.util.concurrent.ConcurrentHashMap;

/** 积分服务（APP_ROLE=points）：收到「订单已创建」，按金额给用户加积分（每 10 元 1 分） */
@Component
@ConditionalOnProperty(name = "app.role", havingValue = "points")
public class PointsSubscriber extends Subscriber {
    private final Map<Long, Integer> points = new ConcurrentHashMap<>();

    public PointsSubscriber(ObjectMapper json) {
        super(json);
    }

    @KafkaListener(id = "points", topics = "${app.topic}", groupId = "points-service")
    public void listen(String value) throws Exception {
        onMessage(value);
    }

    @Override
    protected void apply(OrderCreated e) {
        int add = (int) (e.amount() / 10);
        points.merge(e.userId(), add, Integer::sum);
        log.info("加积分：订单 {} 用户 {} +{}，现在 {}", e.orderId(), e.userId(), add, points.get(e.userId()));
    }

    @Override
    public Map<String, Object> state() {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("service", "points");
        m.put("processed", processed.get());
        m.put("duplicatesSkipped", duplicates.get());
        m.put("points", new TreeMap<>(points));
        return m;
    }
}
