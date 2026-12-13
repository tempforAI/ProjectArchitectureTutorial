package com.example.kafkademo;

import org.springframework.stereotype.Component;

import java.util.*;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicLong;

/**
 * 内存里的统计数据，只为了让演示效果「看得见」。
 * 注意：真实项目里「已处理的事件 id」和「积分」都应该存在数据库里，并且放在同一个事务中更新。
 */
@Component
public class Stats {
    // 积分服务
    final AtomicLong pointsReceived = new AtomicLong();       // 收到的消息条数（包括重复投递的）
    final AtomicLong pointsProcessed = new AtomicLong();      // 真正执行了业务的条数
    final AtomicLong duplicatesSkipped = new AtomicLong();    // 因为「处理过了」而跳过的条数
    final AtomicLong failedAttempts = new AtomicLong();       // 处理失败的次数（含重试）
    final Map<Long, Long> points = new ConcurrentHashMap<>();                 // 用户 id → 积分
    final Map<String, Set<Integer>> assignment = new ConcurrentHashMap<>();   // 消费者 → 它处理过的分区

    // 通知服务（另一个消费组）
    final AtomicLong notifyReceived = new AtomicLong();
    final Map<String, List<String>> timeline = new ConcurrentHashMap<>();     // 订单号 → 按消费顺序排列的事件类型
    final Map<String, Integer> orderPartition = new ConcurrentHashMap<>();    // 订单号 → 所在分区

    // 死信
    final List<Map<String, Object>> deadLetters = Collections.synchronizedList(new ArrayList<>());

    public Map<String, Object> snapshot() {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("pointsService", Map.of(
                "received", pointsReceived.get(),
                "processed", pointsProcessed.get(),
                "duplicatesSkipped", duplicatesSkipped.get(),
                "failedAttempts", failedAttempts.get(),
                "assignment", new TreeMap<>(assignment)));
        m.put("notifyService", Map.of("received", notifyReceived.get()));
        m.put("deadLetters", deadLetters.size());
        return m;
    }
}
