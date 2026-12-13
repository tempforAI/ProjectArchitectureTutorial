package com.example.events;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

import java.util.LinkedHashMap;
import java.util.Map;
import java.util.TreeMap;
import java.util.concurrent.ConcurrentHashMap;

/**
 * 统计服务（APP_ROLE=analytics）：系统上线很久之后才「新加」的订阅者。
 * 它是一个全新的消费组，auto-offset-reset=earliest，所以第一次启动时会从头把历史上所有订单事件读一遍，
 * 马上就能算出「上线前」的销售额。订单服务一行代码都不用改。这是 Kafka 能「保留并回放」消息的价值。
 */
@Component
@ConditionalOnProperty(name = "app.role", havingValue = "analytics")
public class AnalyticsSubscriber extends Subscriber {
    private final Map<Long, Double> salesByProduct = new ConcurrentHashMap<>();

    public AnalyticsSubscriber(ObjectMapper json) {
        super(json);
    }

    @KafkaListener(id = "analytics", topics = "${app.topic}", groupId = "analytics-service")
    public void listen(String value) throws Exception {
        onMessage(value);
    }

    @Override
    protected void apply(OrderCreated e) {
        salesByProduct.merge(e.productId(), e.amount(), Double::sum);
    }

    @Override
    public Map<String, Object> state() {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("service", "analytics");
        m.put("processed", processed.get());
        m.put("duplicatesSkipped", duplicates.get());
        m.put("salesByProduct", new TreeMap<>(salesByProduct));
        return m;
    }
}
