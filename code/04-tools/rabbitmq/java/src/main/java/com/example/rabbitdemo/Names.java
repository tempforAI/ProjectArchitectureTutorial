package com.example.rabbitdemo;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

import java.util.List;

/** 集中管理所有交换机、队列的名字（带前缀，方便 Java、Python 两个版本共用一个 RabbitMQ） */
@Component("names")
public class Names {
    private final String p;

    public Names(@Value("${demo.prefix}") String prefix) {
        this.p = prefix;
    }

    // ---- 三种交换机 ----
    public String fanoutEx() { return p + "order.fanout"; }   // 广播：发给所有绑定的队列
    public String directEx() { return p + "order.direct"; }   // 精确匹配路由键
    public String topicEx() { return p + "order.topic"; }     // 按通配符匹配路由键

    // ---- 演示路由用的队列 ----
    public String sms() { return p + "q.sms"; }
    public String email() { return p + "q.email"; }
    public String invoice() { return p + "q.invoice"; }
    public String paidAll() { return p + "q.paid-all"; }      // 绑定 order.paid.*
    public String cnAll() { return p + "q.cn-all"; }          // 绑定 order.*.cn
    public String audit() { return p + "q.audit"; }           // 绑定 order.#

    public List<String> routingQueues() {
        return List.of(sms(), email(), invoice(), paidAll(), cnAll(), audit());
    }

    // ---- 积分：手动确认 + 死信 ----
    public String points() { return p + "q.points"; }
    public String dlx() { return p + "dlx"; }                 // 死信交换机
    public String dead() { return p + "q.dead"; }             // 死信队列

    // ---- 订单超时：TTL + 死信 实现延迟队列 ----
    public String delayEx() { return p + "order.delay"; }
    public String delayQueue() { return p + "q.order-delay"; }      // 没有消费者，消息在这里「等过期」
    public String timeoutEx() { return p + "order.timeout"; }
    public String timeoutQueue() { return p + "q.order-timeout"; }  // 过期的消息被转到这里，由消费者检查是否超时未付
}
