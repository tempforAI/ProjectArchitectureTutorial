package com.example.order.fulfillment;

import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

import com.example.order.event.OrderPaidEvent;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;

/**
 * v3 新增：三个消费者，订阅同一个主题「订单已支付」，但属于三个不同的消费组（groupId）。
 *
 * 消费组是 Kafka 的关键概念：同一个组里的多个实例「分着」处理消息（负载均衡）；
 * 不同的组「各自完整地」收到每一条消息（广播）。
 * 所以积分、短信、物流各拿到一份，互不影响：物流接口挂了，积分和短信照常处理。
 * 将来要加「发优惠券」「通知数据仓库」，再加一个消费组就行，支付回调一行都不用改。
 */
@Component
public class FulfillmentConsumers {
    private final FulfillmentService fulfillment;
    private final IdempotentRunner once;
    private final ObjectMapper json = new ObjectMapper();

    public FulfillmentConsumers(FulfillmentService fulfillment, IdempotentRunner once) {
        this.fulfillment = fulfillment;
        this.once = once;
    }

    @KafkaListener(topics = "${shop.topic-order-paid}", groupId = "${shop.group-prefix}points")
    public void onPoints(String message) throws JsonProcessingException {
        handlePoints(json.readValue(message, OrderPaidEvent.class));
    }

    @KafkaListener(topics = "${shop.topic-order-paid}", groupId = "${shop.group-prefix}sms")
    public void onSms(String message) throws JsonProcessingException {
        handleSms(json.readValue(message, OrderPaidEvent.class));
    }

    @KafkaListener(topics = "${shop.topic-order-paid}", groupId = "${shop.group-prefix}logistics")
    public void onLogistics(String message) throws JsonProcessingException {
        handleLogistics(json.readValue(message, OrderPaidEvent.class));
    }

    // 下面三个方法也给「同步模式」直接调用（?mode=sync，用来对比响应时间），所以单独拿出来

    public boolean handlePoints(OrderPaidEvent ev) {
        return once.runOnce("points", ev.eventId(), () -> fulfillment.addPoints(ev));
    }

    public boolean handleSms(OrderPaidEvent ev) {
        return once.runOnce("sms", ev.eventId(), () -> {
            fulfillment.callSmsPlatform(ev);
            return null;
        }, r -> fulfillment.recordSms(ev));
    }

    public boolean handleLogistics(OrderPaidEvent ev) {
        return once.runOnce("logistics", ev.eventId(), () -> fulfillment.callLogisticsCompany(ev),
                trackingNo -> fulfillment.recordShipment(ev, trackingNo));
    }
}
