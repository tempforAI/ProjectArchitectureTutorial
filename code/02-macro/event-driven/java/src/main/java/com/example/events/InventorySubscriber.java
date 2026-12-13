package com.example.events;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

import java.util.LinkedHashMap;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

/** 库存服务（APP_ROLE=inventory）：收到「订单已创建」，扣减库存 */
@Component
@ConditionalOnProperty(name = "app.role", havingValue = "inventory")
public class InventorySubscriber extends Subscriber {
    private final Map<Long, Integer> stock = new ConcurrentHashMap<>(Map.of(1L, 100, 2L, 50, 3L, 20));

    public InventorySubscriber(ObjectMapper json) {
        super(json);
    }

    // groupId 是「消费组」：同一组里的多个实例分摊消息；不同的组各自完整地收到一份。
    // 库存、积分、通知用不同的组，所以每个订单事件，三个服务都会收到
    @KafkaListener(id = "inventory", topics = "${app.topic}", groupId = "inventory-service")
    public void listen(String value) throws Exception {
        onMessage(value);
    }

    @Override
    protected void apply(OrderCreated e) {
        stock.merge(e.productId(), -e.quantity(), Integer::sum);
        log.info("扣库存：订单 {} 商品 {} -{}，剩余 {}", e.orderId(), e.productId(), e.quantity(), stock.get(e.productId()));
    }

    @Override
    public Map<String, Object> state() {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("service", "inventory");
        m.put("processed", processed.get());
        m.put("duplicatesSkipped", duplicates.get());
        m.put("stock", new java.util.TreeMap<>(stock));
        return m;
    }
}
