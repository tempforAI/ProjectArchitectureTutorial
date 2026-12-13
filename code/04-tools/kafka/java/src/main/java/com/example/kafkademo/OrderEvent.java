package com.example.kafkademo;

/**
 * 订单事件：一条 Kafka 消息的内容（序列化成 JSON 字符串发出去）。
 *
 * @param eventId 事件的唯一编号。消费者靠它判断「这条我是不是已经处理过」（幂等消费的关键）
 * @param orderId 订单号。同时也是消息的 key：同一个订单的事件进同一个分区，才能保证先后顺序
 * @param type    CREATED（已下单）/ PAID（已支付）/ SHIPPED（已发货）
 * @param demo    演示开关：null 正常；redeliver 模拟「处理完还没提交 offset 就崩了」；
 *                redeliver-unsafe 同上但消费者故意不做幂等检查；poison 一条永远处理失败的「毒消息」
 */
public record OrderEvent(String eventId, String orderId, long userId, String type, long amount,
                         String demo, long ts) {
}
