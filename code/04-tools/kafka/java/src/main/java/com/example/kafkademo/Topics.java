package com.example.kafkademo;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

/** 集中管理 topic 名字和消费组名字（带前缀，方便 Java、Python 两个版本共用一个 Kafka） */
@Component("topics")
public class Topics {
    private final String prefix;

    public Topics(@Value("${demo.prefix}") String prefix) {
        this.prefix = prefix;
    }

    /** 主 topic：所有订单事件 */
    public String orders() { return prefix + "order-events"; }

    /** 死信 topic：重试几次仍然失败的消息放这里，等人工处理 */
    public String dlt() { return orders() + ".DLT"; }

    /** 积分服务的消费组：订单支付后给用户加积分 */
    public String pointsGroup() { return prefix + "points-service"; }

    /** 通知服务的消费组：每个事件都发一条通知。和积分服务是两个独立的组，各自完整地收一遍所有消息 */
    public String notifyGroup() { return prefix + "notify-service"; }

    public String dltGroup() { return prefix + "dlt-viewer"; }
}
