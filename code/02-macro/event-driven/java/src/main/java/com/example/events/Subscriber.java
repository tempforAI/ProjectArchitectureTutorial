package com.example.events;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import java.util.Map;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;

/**
 * 所有订阅者的公共部分：解析消息、按 eventId 去重、计数。
 *
 * 为什么要去重？Kafka 默认保证「至少投递一次」：消费者处理完、还没来得及提交进度就重启了，
 * 同一条消息会再收到一次。所以订阅者必须是「幂等」的：同一个事件处理两次，效果和一次一样。
 * 这里用内存里的 Set 记住处理过的 eventId；真实项目要存进数据库（比如一张 processed_event 表加唯一索引）。
 */
public abstract class Subscriber {
    protected final Logger log = LoggerFactory.getLogger(getClass());
    private final ObjectMapper json;
    private final Set<String> seen = ConcurrentHashMap.newKeySet();
    protected final AtomicInteger processed = new AtomicInteger();
    protected final AtomicInteger duplicates = new AtomicInteger();

    protected Subscriber(ObjectMapper json) {
        this.json = json;
    }

    /** 每收到一条消息调用一次 */
    protected void onMessage(String value) throws Exception {
        OrderCreated e = json.readValue(value, OrderCreated.class);
        if (!seen.add(e.eventId())) {
            duplicates.incrementAndGet();
            log.info("重复的事件 {}（订单 {}），跳过", e.eventId().substring(0, 8), e.orderId());
            return;
        }
        apply(e);
        processed.incrementAndGet();
    }

    /** 各个订阅者自己的业务：拿到事件以后做什么 */
    protected abstract void apply(OrderCreated e) throws Exception;

    /** 给 GET /state 用：看看这个服务现在的状态 */
    public abstract Map<String, Object> state();
}
