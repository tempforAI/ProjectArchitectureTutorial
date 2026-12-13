package com.example.kafkademo;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.kafka.support.Acknowledgment;
import org.springframework.stereotype.Component;

import java.time.Duration;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;

/**
 * 积分服务：订单「已支付」时给用户加积分。
 *
 * 演示三件事：
 * 1. 消费者组：concurrency = 2，一个组里有 2 个消费者，分摊 3 个分区（一个拿 2 个，一个拿 1 个）。
 * 2. 幂等消费：Kafka 只保证「至少投递一次」，同一条消息可能被投递多次，
 *    所以我们用 eventId 记录「处理过的事件」，重复来的直接跳过，积分不会被加两次。
 * 3. 重试 + 死信：处理抛异常时，由 KafkaConfig 里配置的错误处理器负责重试和转发到死信 topic。
 */
@Component
public class PointsConsumer {

    private static final Logger log = LoggerFactory.getLogger(PointsConsumer.class);

    private final Stats stats;
    private final ObjectMapper json;
    // 已处理的事件 id。真实项目里放数据库（唯一索引）或 Redis（SET NX + 过期时间），而且要和业务更新放在同一个事务里
    private final Set<String> processedEventIds = ConcurrentHashMap.newKeySet();
    // 只用于演示「模拟崩溃」：记录哪些事件已经故意重投过一次，防止无限重投
    private final Set<String> simulatedCrash = ConcurrentHashMap.newKeySet();

    public PointsConsumer(Stats stats, ObjectMapper json) {
        this.stats = stats;
        this.json = json;
    }

    @KafkaListener(id = "points", topics = "#{topics.orders()}", groupId = "#{topics.pointsGroup()}",
            concurrency = "2", containerFactory = "pointsFactory")
    public void onMessage(ConsumerRecord<String, String> record, Acknowledgment ack) throws Exception {
        OrderEvent e = json.readValue(record.value(), OrderEvent.class);
        stats.pointsReceived.incrementAndGet();
        // 记录「哪个消费者线程处理了哪个分区」，用来观察消费者组是怎么分配分区的
        String consumer = Thread.currentThread().getName().replaceAll("-C-\\d+$", "");
        stats.assignment.computeIfAbsent(consumer, k -> ConcurrentHashMap.newKeySet()).add(record.partition());

        // 毒消息：模拟一条永远处理不了的消息（比如数据格式错误、依赖的数据不存在）
        if ("poison".equals(e.demo())) {
            stats.failedAttempts.incrementAndGet();
            log.warn("处理失败（第 {} 次失败）：event={}", stats.failedAttempts.get(), e.eventId());
            throw new IllegalArgumentException("订单 " + e.orderId() + " 的数据有问题，无法计算积分");
        }

        boolean unsafe = "redeliver-unsafe".equals(e.demo());
        synchronized (this) {
            // ① 幂等检查：这条事件处理过了吗？处理过就直接确认、跳过
            if (!unsafe && processedEventIds.contains(e.eventId())) {
                stats.duplicatesSkipped.incrementAndGet();
                ack.acknowledge();
                return;
            }
            // ② 执行业务：已支付的订单，按金额加积分
            if ("PAID".equals(e.type())) {
                stats.points.merge(e.userId(), e.amount(), Long::sum);
            }
            // ③ 记下「已处理」
            processedEventIds.add(e.eventId());
            stats.pointsProcessed.incrementAndGet();
        }

        // 模拟：业务已经做完，但提交 offset 之前进程崩溃 / 发生了再平衡。
        // nack 会让容器「退回」到这条消息的 offset，稍后重新投递，效果和重启后重新消费一模一样
        if (e.demo() != null && e.demo().startsWith("redeliver") && simulatedCrash.add(e.eventId())) {
            ack.nack(Duration.ofMillis(200));
            return;
        }
        // ④ 一切顺利，提交 offset：告诉 Kafka「这条以及之前的我都处理完了」
        ack.acknowledge();
    }

    public long points(long userId) {
        return stats.points.getOrDefault(userId, 0L);
    }
}
