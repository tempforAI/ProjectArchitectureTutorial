package com.example.order.event;

import java.util.concurrent.TimeUnit;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.stereotype.Component;

import com.fasterxml.jackson.databind.ObjectMapper;

/** v3 新增：把事件发到 Kafka */
@Component
public class EventPublisher {
    private final KafkaTemplate<String, String> kafka;
    private final ObjectMapper json = new ObjectMapper();
    private final String topic;

    public EventPublisher(KafkaTemplate<String, String> kafka, @Value("${shop.topic-order-paid}") String topic) {
        this.kafka = kafka;
        this.topic = topic;
    }

    /**
     * 同步等待 Kafka 确认写入（最多 5 秒），一般只要几毫秒。
     * 用订单号做消息的 key：同一个订单的消息一定进同一个分区，保证先后顺序。
     * 发送失败会抛异常 → 支付回调返回 500 → 支付平台过一会儿重试 → 重试时会再发一次。
     * 也就是说，我们借用了支付平台的重试，保证「至少发出去一次」。
     */
    public void publish(OrderPaidEvent ev) {
        try {
            kafka.send(topic, String.valueOf(ev.orderId()), json.writeValueAsString(ev)).get(5, TimeUnit.SECONDS);
        } catch (Exception e) {
            throw new IllegalStateException("发送 Kafka 消息失败：" + e.getMessage(), e);
        }
    }
}
