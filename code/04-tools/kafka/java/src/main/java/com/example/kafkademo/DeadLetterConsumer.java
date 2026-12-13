package com.example.kafkademo;

import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.common.header.Header;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

import java.nio.charset.StandardCharsets;
import java.util.LinkedHashMap;
import java.util.Map;

/**
 * 死信查看器：把死信 topic 里的消息读出来，放进内存，供 GET /dlt 查看。
 * 真实项目里通常是：告警通知值班的人 → 人工排查原因 → 修好数据后把消息重新投回主 topic。
 */
@Component
public class DeadLetterConsumer {

    private final Stats stats;

    public DeadLetterConsumer(Stats stats) {
        this.stats = stats;
    }

    @KafkaListener(id = "dlt", topics = "#{topics.dlt()}", groupId = "#{topics.dltGroup()}")
    public void onMessage(ConsumerRecord<String, String> record) {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("key", record.key());
        m.put("value", record.value());
        // DeadLetterPublishingRecoverer 会把异常信息放在消息头里，排查问题时非常有用
        Header h = record.headers().lastHeader("kafka_dlt-exception-message");
        String error = h == null ? null : new String(h.value(), StandardCharsets.UTF_8);
        // spring-kafka 会在原始异常外面包一层「Listener method ... threw exception; 原因」，这里只保留原因部分
        if (error != null && error.contains("threw exception; ")) {
            error = error.substring(error.indexOf("threw exception; ") + "threw exception; ".length());
        }
        m.put("error", error);
        stats.deadLetters.add(m);
    }
}
