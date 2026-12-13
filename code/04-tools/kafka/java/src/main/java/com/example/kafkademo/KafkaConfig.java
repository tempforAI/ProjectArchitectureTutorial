package com.example.kafkademo;

import org.apache.kafka.clients.admin.NewTopic;
import org.apache.kafka.common.TopicPartition;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.kafka.config.ConcurrentKafkaListenerContainerFactory;
import org.springframework.kafka.config.TopicBuilder;
import org.springframework.kafka.core.ConsumerFactory;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.kafka.listener.ContainerProperties;
import org.springframework.kafka.listener.DeadLetterPublishingRecoverer;
import org.springframework.kafka.listener.DefaultErrorHandler;
import org.springframework.util.backoff.FixedBackOff;

@Configuration
public class KafkaConfig {

    /** 启动时自动建 topic：3 个分区（最多 3 个消费者能并行），1 个副本（单节点演示环境只能是 1） */
    @Bean
    public NewTopic orderEventsTopic(Topics topics) {
        return TopicBuilder.name(topics.orders()).partitions(3).replicas(1).build();
    }

    @Bean
    public NewTopic deadLetterTopic(Topics topics) {
        return TopicBuilder.name(topics.dlt()).partitions(1).replicas(1).build();
    }

    /**
     * 积分服务专用的监听容器：
     * 1. 手动确认（MANUAL_IMMEDIATE）：业务处理成功后我们自己调用 ack.acknowledge() 才提交 offset。
     * 2. 出错重试 + 死信：失败后隔 500 毫秒重试，再失败再重试，一共试 3 次（1 次 + 2 次重试），
     *    还不行就把消息原样发到死信 topic（order-events.DLT），然后提交 offset，继续处理后面的消息。
     *    这样一条「毒消息」不会把整个分区卡死。
     */
    @Bean
    public ConcurrentKafkaListenerContainerFactory<String, String> pointsFactory(
            ConsumerFactory<String, String> consumerFactory, KafkaTemplate<String, String> template) {
        var factory = new ConcurrentKafkaListenerContainerFactory<String, String>();
        factory.setConsumerFactory(consumerFactory);
        factory.getContainerProperties().setAckMode(ContainerProperties.AckMode.MANUAL_IMMEDIATE);

        // 分区号给 -1：不指定分区，让 Kafka 自己选
        var recoverer = new DeadLetterPublishingRecoverer(template,
                (record, ex) -> new TopicPartition(record.topic() + ".DLT", -1));
        factory.setCommonErrorHandler(new DefaultErrorHandler(recoverer, new FixedBackOff(500L, 2)));
        return factory;
    }
}
