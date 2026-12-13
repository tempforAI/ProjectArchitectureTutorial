package com.example.rabbitdemo;

import org.springframework.amqp.core.*;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

/**
 * 声明所有交换机、队列、绑定。Spring 启动时会自动在 RabbitMQ 里创建它们（已存在就跳过）。
 * durable = true：RabbitMQ 重启后交换机和队列还在（消息本身是否保留，还要看发送时是否设为持久化）。
 */
@Configuration
public class RabbitConfig {

    @Bean
    public Declarables routingTopology(Names n) {
        FanoutExchange fanout = new FanoutExchange(n.fanoutEx(), true, false);
        DirectExchange direct = new DirectExchange(n.directEx(), true, false);
        TopicExchange topic = new TopicExchange(n.topicEx(), true, false);

        Queue sms = QueueBuilder.durable(n.sms()).build();
        Queue email = QueueBuilder.durable(n.email()).build();
        Queue invoice = QueueBuilder.durable(n.invoice()).build();
        Queue paidAll = QueueBuilder.durable(n.paidAll()).build();
        Queue cnAll = QueueBuilder.durable(n.cnAll()).build();
        Queue audit = QueueBuilder.durable(n.audit()).build();

        return new Declarables(fanout, direct, topic, sms, email, invoice, paidAll, cnAll, audit,
                // fanout：不看路由键，绑定的队列每个都收到一份
                BindingBuilder.bind(sms).to(fanout),
                BindingBuilder.bind(email).to(fanout),
                // direct：路由键完全相等才投递
                BindingBuilder.bind(invoice).to(direct).with("invoice"),
                // topic：* 匹配一个单词，# 匹配零个或多个单词（单词之间用 . 分隔）
                BindingBuilder.bind(paidAll).to(topic).with("order.paid.*"),
                BindingBuilder.bind(cnAll).to(topic).with("order.*.cn"),
                BindingBuilder.bind(audit).to(topic).with("order.#"));
    }

    /** 积分队列：消费者拒绝（nack 且不重新入队）的消息，会被转到死信交换机，最后落进死信队列 */
    @Bean
    public Declarables pointsTopology(Names n) {
        DirectExchange direct = new DirectExchange(n.directEx(), true, false);
        FanoutExchange dlx = new FanoutExchange(n.dlx(), true, false);
        Queue dead = QueueBuilder.durable(n.dead()).build();
        Queue points = QueueBuilder.durable(n.points())
                .deadLetterExchange(n.dlx())          // 这个队列的「死信」送到哪个交换机
                .build();
        return new Declarables(dlx, dead, points,
                BindingBuilder.bind(dead).to(dlx),
                BindingBuilder.bind(points).to(direct).with("points"));
    }

    /**
     * 延迟队列（订单超时取消）：
     * 消息先进 q.order-delay，这个队列没有消费者，并且设置了 TTL（消息存活时间）。
     * 时间一到，消息「过期死亡」，按 x-dead-letter-exchange 被转发到 order.timeout 交换机，
     * 再进入 q.order-timeout，由消费者检查订单是否还没付款，没付就取消。
     */
    @Bean
    public Declarables delayTopology(Names n, @Value("${demo.order-timeout-ms}") long timeoutMs) {
        DirectExchange delayEx = new DirectExchange(n.delayEx(), true, false);
        DirectExchange timeoutEx = new DirectExchange(n.timeoutEx(), true, false);
        Queue delay = QueueBuilder.durable(n.delayQueue())
                .ttl((int) timeoutMs)                 // 队列里每条消息最多存活这么久
                .deadLetterExchange(n.timeoutEx())    // 过期后转发到这里
                .deadLetterRoutingKey("timeout")
                .build();
        Queue timeout = QueueBuilder.durable(n.timeoutQueue()).build();
        return new Declarables(delayEx, timeoutEx, delay, timeout,
                BindingBuilder.bind(delay).to(delayEx).with("order"),
                BindingBuilder.bind(timeout).to(timeoutEx).with("timeout"));
    }
}
