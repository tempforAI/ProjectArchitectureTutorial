package com.example.events;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * 通知服务（APP_ROLE=notification）：收到「订单已创建」，给用户发短信。
 * 故意让每条短信慢 1 秒（模拟调用短信平台），用来证明：它再慢，也拖不慢下单接口。
 */
@Component
@ConditionalOnProperty(name = "app.role", havingValue = "notification")
public class NotificationSubscriber extends Subscriber {
    private final List<String> sent = Collections.synchronizedList(new ArrayList<>());

    public NotificationSubscriber(ObjectMapper json) {
        super(json);
    }

    @KafkaListener(id = "notification", topics = "${app.topic}", groupId = "notification-service")
    public void listen(String value) throws Exception {
        onMessage(value);
    }

    @Override
    protected void apply(OrderCreated e) throws InterruptedException {
        Thread.sleep(1000);   // 模拟短信平台很慢
        String msg = "【短信】用户 " + e.userId() + "：您的订单 " + e.orderId() + " 已创建";
        sent.add(msg);
        log.info(msg);
    }

    @Override
    public Map<String, Object> state() {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("service", "notification");
        m.put("processed", processed.get());
        m.put("duplicatesSkipped", duplicates.get());
        synchronized (sent) {
            m.put("lastSent", sent.subList(Math.max(0, sent.size() - 3), sent.size()).toArray());
        }
        return m;
    }
}
