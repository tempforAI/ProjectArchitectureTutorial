package com.example.order.fulfillment;

import java.sql.Timestamp;
import java.time.LocalDateTime;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.TreeMap;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicLong;
import java.util.function.Consumer;
import java.util.function.Supplier;

import org.springframework.dao.DuplicateKeyException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;
import org.springframework.transaction.support.TransactionTemplate;

/**
 * v3 新增：幂等消费的通用写法。
 *
 * Kafka 保证「至少投递一次」，不保证「只投递一次」：消费者处理完、还没来得及提交位置就重启了，
 * 这条消息会再来一次；支付平台重复回调，也会让同一个事件再发一次。
 * 所以每个消费者都要能识别「这件事我做过了」。
 *
 * 做法分三步：
 *   1. 先查 consumed_event 表：(消费者名, 事件id) 已经有了，说明做过，直接跳过；
 *   2. 调外部接口（如果有），放在事务外面，不占数据库连接；
 *   3. 一个短事务：插入 (消费者名, 事件id) + 写业务数据。主键冲突说明另一个线程刚做完，跳过；
 *      出错整个回滚，消费记录也没了，下次重投时还会再处理。
 * 第 1 步和第 3 步之间有一个很小的窗口，两条重复消息同时到达时，外部接口可能被调两次。
 * 要做到绝对不重复，得靠外部接口自己支持「幂等号」（比如短信平台按 eventId 去重），见正文 6.3.5。
 */
@Component
public class IdempotentRunner {
    private final JdbcTemplate jdbc;
    private final TransactionTemplate tx;
    private final Map<String, AtomicLong> processed = new ConcurrentHashMap<>();
    private final Map<String, AtomicLong> skipped = new ConcurrentHashMap<>();

    public IdempotentRunner(JdbcTemplate jdbc, TransactionTemplate tx) {
        this.jdbc = jdbc;
        this.tx = tx;
    }

    /** 没有外部调用的版本，比如加积分 */
    public boolean runOnce(String consumer, String eventId, Runnable write) {
        return runOnce(consumer, eventId, () -> null, r -> write.run());
    }

    /** 返回 true 表示真的执行了，false 表示是重复消息、已跳过 */
    public <T> boolean runOnce(String consumer, String eventId, Supplier<T> external, Consumer<T> write) {
        Integer done = jdbc.queryForObject("SELECT COUNT(*) FROM consumed_event WHERE consumer = ? AND event_id = ?",
                Integer.class, consumer, eventId);
        if (done != null && done > 0) {
            return count(skipped, consumer, false);
        }
        T result = external.get();                      // 外部调用：在事务外面
        try {
            tx.executeWithoutResult(status -> {         // 短事务：记录 + 写业务数据
                jdbc.update("INSERT INTO consumed_event (consumer, event_id, created_at) VALUES (?, ?, ?)",
                        consumer, eventId, Timestamp.valueOf(LocalDateTime.now()));
                write.accept(result);
            });
        } catch (DuplicateKeyException e) {
            return count(skipped, consumer, false);
        }
        return count(processed, consumer, true);
    }

    private static boolean count(Map<String, AtomicLong> counter, String consumer, boolean ret) {
        counter.computeIfAbsent(consumer, k -> new AtomicLong()).incrementAndGet();
        return ret;
    }

    public Map<String, Object> stats() {
        Map<String, Object> m = new TreeMap<>();
        for (String c : new String[]{"points", "sms", "logistics"}) {
            Map<String, Object> one = new LinkedHashMap<>();
            one.put("processed", processed.getOrDefault(c, new AtomicLong()).get());
            one.put("duplicatesSkipped", skipped.getOrDefault(c, new AtomicLong()).get());
            m.put(c, one);
        }
        return m;
    }
}
