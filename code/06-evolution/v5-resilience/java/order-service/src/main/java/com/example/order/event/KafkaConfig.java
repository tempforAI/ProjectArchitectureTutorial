package com.example.order.event;

import org.apache.kafka.clients.admin.NewTopic;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.kafka.listener.DefaultErrorHandler;
import org.springframework.util.backoff.FixedBackOff;

@Configuration
public class KafkaConfig {
    /** 启动时自动建主题：3 个分区（最多 3 个消费者实例并行处理），本地只有 1 个 Kafka 节点所以 1 个副本 */
    @Bean
    public NewTopic orderPaidTopic(@Value("${shop.topic-order-paid}") String topic) {
        return new NewTopic(topic, 3, (short) 1);
    }

    /** v5 新增：秒杀订单主题 */
    @Bean
    public NewTopic seckillTopic(@Value("${shop.topic-seckill}") String topic) {
        return new NewTopic(topic, 3, (short) 1);
    }

    /**
     * 消费失败怎么办：每隔 1 秒重试，最多 120 次（约 2 分钟）。
     * 比如物流公司接口挂了，物流消费者会一直重试，接口恢复后自动补上；
     * 期间支付回调、积分、短信都不受影响。
     * 生产环境重试用尽后，应该把消息转进「死信主题」（DeadLetterPublishingRecoverer），人工处理。
     */
    @Bean
    public DefaultErrorHandler errorHandler() {
        return new DefaultErrorHandler(new FixedBackOff(1000L, 120));
    }
}
