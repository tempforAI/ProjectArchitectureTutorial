package com.example.events;

import org.apache.kafka.clients.admin.NewTopic;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.kafka.config.TopicBuilder;

/** 启动时自动创建主题 order-events（已经存在就什么也不做） */
@Configuration
public class KafkaTopicConfig {
    @Bean
    public NewTopic orderEvents(@Value("${app.topic}") String topic) {
        // 3 个分区：同一个消费组最多可以有 3 个实例并行消费。
        // 发送时用 orderId 做消息的 key，同一个订单的事件总在同一个分区，保证先后顺序
        return TopicBuilder.name(topic).partitions(3).replicas(1).build();
    }
}
