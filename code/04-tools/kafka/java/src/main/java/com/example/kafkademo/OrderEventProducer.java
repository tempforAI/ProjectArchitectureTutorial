package com.example.kafkademo;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.apache.kafka.clients.producer.RecordMetadata;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.stereotype.Service;

import java.util.Map;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

/** 生产者：把订单事件发到 Kafka */
@Service
public class OrderEventProducer {

    private final KafkaTemplate<String, String> template;
    private final Topics topics;
    private final ObjectMapper json;

    public OrderEventProducer(KafkaTemplate<String, String> template, Topics topics, ObjectMapper json) {
        this.template = template;
        this.topics = topics;
        this.json = json;
    }

    public Map<String, Object> send(String orderId, long userId, String type, long amount, String demo) {
        OrderEvent event = new OrderEvent(UUID.randomUUID().toString(), orderId, userId, type, amount, demo,
                System.currentTimeMillis());
        try {
            // key = 订单号：Kafka 按 key 的哈希值选分区，同一个订单的所有事件一定落在同一个分区，
            // 而一个分区内的消息是严格有序的，所以「下单 → 支付 → 发货」不会乱序
            RecordMetadata meta = template.send(topics.orders(), orderId, json.writeValueAsString(event))
                    .get(10, TimeUnit.SECONDS)   // 演示里同步等结果，方便把分区和 offset 返回给你看；高吞吐时用回调
                    .getRecordMetadata();
            return Map.of("eventId", event.eventId(), "orderId", orderId, "type", type,
                    "partition", meta.partition(), "offset", meta.offset());
        } catch (JsonProcessingException e) {
            throw new IllegalStateException(e);
        } catch (Exception e) {
            throw new IllegalStateException("发送失败：" + e.getMessage(), e);
        }
    }
}
