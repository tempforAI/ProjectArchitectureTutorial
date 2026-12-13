package com.example.kafkademo;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

import java.util.ArrayList;
import java.util.Collections;

/**
 * 通知服务：另一个消费组。它和积分服务互不影响，各自从头到尾完整地收一遍所有消息。
 * 这就是 Kafka「发布订阅」的效果：生产者只发一次，想用这份数据的服务各建一个消费组就行。
 *
 * 顺便记录每个订单的事件按什么顺序被消费，用来验证「同一个订单的事件不会乱序」。
 */
@Component
public class NotifyConsumer {

    private final Stats stats;
    private final ObjectMapper json;

    public NotifyConsumer(Stats stats, ObjectMapper json) {
        this.stats = stats;
        this.json = json;
    }

    @KafkaListener(id = "notify", topics = "#{topics.orders()}", groupId = "#{topics.notifyGroup()}")
    public void onMessage(ConsumerRecord<String, String> record) throws Exception {
        OrderEvent e = json.readValue(record.value(), OrderEvent.class);
        stats.notifyReceived.incrementAndGet();
        stats.timeline.computeIfAbsent(e.orderId(), k -> Collections.synchronizedList(new ArrayList<>()))
                .add(e.type());
        stats.orderPartition.put(e.orderId(), record.partition());
    }
}
