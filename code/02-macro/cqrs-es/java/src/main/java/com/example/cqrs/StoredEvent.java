package com.example.cqrs;

import java.util.Map;

/**
 * 存进事件存储的一条事件。
 *
 * seq：全局序号，所有订单的事件排成一条长队，投影靠它知道「我处理到哪了」。
 * version：这个订单自己的第几个事件，从 1 开始，乐观并发控制靠它。
 * type：事件类型，一律用过去时，比如 OrderPlaced（订单已下）。
 * data：事件携带的数据，只记事实，不记「该怎么处理」。
 */
public record StoredEvent(long seq, String eventId, String orderId, int version,
                          String type, Map<String, Object> data, String occurredAt) {
}
