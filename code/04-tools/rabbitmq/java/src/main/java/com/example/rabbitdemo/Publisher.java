package com.example.rabbitdemo;

import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

import java.util.UUID;
import java.util.concurrent.TimeUnit;

/** 生产者：发消息并等待 broker 的「发布确认」 */
@Service
public class Publisher {

    private final RabbitTemplate template;

    public Publisher(RabbitTemplate template) {
        this.template = template;
        // 消息路由不到任何队列（比如路由键写错了）时，RabbitMQ 会把它退回来，这里打个日志。
        // 不开 mandatory 的话，这种消息会被悄悄丢掉，你根本不知道
        template.setReturnsCallback(r -> System.out.printf("消息被退回：exchange=%s routingKey=%s 原因=%s%n",
                r.getExchange(), r.getRoutingKey(), r.getReplyText()));
    }

    /**
     * 发送结果。confirmed：broker 已经安全收下；routed：至少进了一个队列。
     * 注意两者不是一回事：路由键写错时，broker 照样会确认（它确实收到了），但消息会被退回、没进任何队列。
     */
    public record Result(boolean confirmed, boolean routed) {}

    /** 发送一条持久化消息，并同步等待 broker 确认 */
    public Result send(String exchange, String routingKey, String body) {
        CorrelationData cd = new CorrelationData(UUID.randomUUID().toString());
        template.convertAndSend(exchange, routingKey, body, m -> {
            m.getMessageProperties().setDeliveryMode(MessageDeliveryMode.PERSISTENT); // 持久化：写盘，broker 重启不丢
            return m;
        }, cd);
        try {
            // 演示里同步等确认；高吞吐时应该异步处理确认结果，没确认的消息记下来重发
            boolean ack = cd.getFuture().get(5, TimeUnit.SECONDS).isAck();
            // 被退回的消息会先于确认到达，并记在 CorrelationData 上
            return new Result(ack, cd.getReturned() == null);
        } catch (Exception e) {
            return new Result(false, false);
        }
    }
}
