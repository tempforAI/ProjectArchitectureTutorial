package com.example.rabbitdemo;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.support.AmqpHeaders;
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.stereotype.Component;

import java.io.IOException;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

@Component
public class Listeners {

    private final Store store;
    private final ObjectMapper json;

    public Listeners(Store store, ObjectMapper json) {
        this.store = store;
        this.json = json;
    }

    /** 路由演示：六个队列各一个消费者，只把收到的消息记下来，方便看「哪条消息进了哪个队列」 */
    @RabbitListener(queues = "#{names.routingQueues()}")
    public void onRouted(Message message, @Header(AmqpHeaders.CONSUMER_QUEUE) String queue) {
        String rk = message.getMessageProperties().getReceivedRoutingKey();
        store.record(queue, rk + " | " + new String(message.getBody()));
    }

    /**
     * 积分服务：手动确认（ackMode = MANUAL）。
     * 处理成功 → basicAck，RabbitMQ 才把消息从队列里删掉；
     * 处理失败 → basicNack(requeue=false)，消息不回队列，而是进死信队列。
     * 如果 requeue=true，一条永远处理不了的消息会被无限次重新投递，CPU 打满、日志刷屏。
     */
    @RabbitListener(queues = "#{names.points()}", ackMode = "MANUAL")
    public void onPoints(Message message, Channel channel) throws IOException {
        long tag = message.getMessageProperties().getDeliveryTag();
        try {
            JsonNode e = json.readTree(message.getBody());
            if (e.path("poison").asBoolean()) {
                throw new IllegalArgumentException("积分规则不存在，无法处理");
            }
            store.points.merge(e.get("userId").asLong(), e.get("amount").asLong(), Long::sum);
            channel.basicAck(tag, false);
        } catch (Exception ex) {
            System.out.println("积分处理失败，拒绝并转入死信：" + ex.getMessage());
            channel.basicNack(tag, false, false);   // 最后一个参数 requeue=false
        }
    }

    /** 死信队列：x-death 消息头里记录了它从哪个队列、因为什么原因「死」的 */
    @RabbitListener(queues = "#{names.dead()}")
    public void onDead(Message message) {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("body", new String(message.getBody()));
        Object xDeath = message.getMessageProperties().getHeaders().get("x-death");
        if (xDeath instanceof List<?> list && !list.isEmpty() && list.get(0) instanceof Map<?, ?> d) {
            m.put("fromQueue", String.valueOf(d.get("queue")));
            m.put("reason", String.valueOf(d.get("reason")));   // rejected：被拒绝；expired：过期；maxlen：队列满
        }
        store.dead.add(m);
    }

    /** 订单超时检查：消息在延迟队列里「等」了 TTL 那么久之后才到这里 */
    @RabbitListener(queues = "#{names.timeoutQueue()}")
    public void onOrderTimeout(String orderId) {
        // 只取消「还没付款」的订单。已经付款的什么都不做，这一步本身就是幂等的
        boolean cancelled = store.orders.replace(orderId, "UNPAID", "CANCELLED");
        if (cancelled) {
            store.orderClosedAfterMs.put(orderId, System.currentTimeMillis() - store.orderCreatedAt.get(orderId));
            System.out.println("订单超时未支付，已取消并释放库存：" + orderId);
        }
    }
}
