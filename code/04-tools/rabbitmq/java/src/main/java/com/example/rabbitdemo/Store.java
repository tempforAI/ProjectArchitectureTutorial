package com.example.rabbitdemo;

import org.springframework.stereotype.Component;

import java.util.*;
import java.util.concurrent.ConcurrentHashMap;

/** 内存里的「数据库」和演示统计。真实项目里订单、积分都在数据库里 */
@Component
public class Store {
    /** 每个队列收到了哪些消息（路由键 + 内容），用来观察路由结果 */
    final Map<String, List<String>> received = new ConcurrentHashMap<>();
    /** 订单号 → 状态（UNPAID 待支付 / PAID 已支付 / CANCELLED 超时取消） */
    final Map<String, String> orders = new ConcurrentHashMap<>();
    final Map<String, Long> orderCreatedAt = new ConcurrentHashMap<>();
    final Map<String, Long> orderClosedAfterMs = new ConcurrentHashMap<>();
    /** 用户 → 积分 */
    final Map<Long, Long> points = new ConcurrentHashMap<>();
    /** 死信队列里收到的消息 */
    final List<Map<String, Object>> dead = Collections.synchronizedList(new ArrayList<>());

    void record(String queue, String line) {
        received.computeIfAbsent(queue, k -> Collections.synchronizedList(new ArrayList<>())).add(line);
    }
}
