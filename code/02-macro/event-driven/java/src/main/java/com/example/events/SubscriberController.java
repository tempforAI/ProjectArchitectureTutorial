package com.example.events;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.autoconfigure.condition.ConditionalOnExpression;
import org.springframework.kafka.config.KafkaListenerEndpointRegistry;
import org.springframework.kafka.listener.MessageListenerContainer;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.Map;

/**
 * 订阅者的管理接口：查看状态、暂停、恢复。
 * 「暂停」模拟这个服务下线了一段时间（比如在发布新版本）：暂停期间事件会在 Kafka 里排队，
 * 恢复后从上次的位置接着处理，一条都不会少。
 */
@RestController
@ConditionalOnExpression("'${app.role}' != 'order'")   // 除了订单服务，其他角色都是订阅者
public class SubscriberController {
    private final Subscriber subscriber;
    private final KafkaListenerEndpointRegistry registry;
    private final String role;

    public SubscriberController(Subscriber subscriber, KafkaListenerEndpointRegistry registry,
                                @Value("${app.role}") String role) {
        this.subscriber = subscriber;
        this.registry = registry;
        this.role = role;
    }

    @GetMapping("/state")
    public Map<String, Object> state() {
        Map<String, Object> m = new java.util.LinkedHashMap<>(subscriber.state());
        m.put("paused", container().isPauseRequested());
        return m;
    }

    @PostMapping("/admin/pause")
    public Map<String, Object> pause() {
        container().pause();
        return Map.of("message", role + " 已暂停消费，新事件会在 Kafka 里排队");
    }

    @PostMapping("/admin/resume")
    public Map<String, Object> resume() {
        container().resume();
        return Map.of("message", role + " 已恢复消费，会从上次的位置接着处理");
    }

    private MessageListenerContainer container() {
        return registry.getListenerContainer(role);   // @KafkaListener 的 id 和角色名相同
    }
}
