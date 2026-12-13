package com.example.cqrs;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.LinkedBlockingQueue;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

/**
 * 投影器：把事件存储里的新事件，一个个喂给所有投影。
 *
 * 关键设计：
 *   1. 异步：写入方把事件丢进队列就走，投影在后台线程慢慢算。所以读模型会比写模型「晚一点」，
 *      这就是最终一致。PROJECTION_DELAY_MS 可以把这个「晚一点」故意放大，方便观察。
 *   2. 记位置：position 记住处理到了第几号事件。重复收到旧事件（seq ≤ position）就跳过，天然幂等。
 *   3. 可重建：读模型随时可以清空，从第 1 号事件重新回放一遍。读模型坏了、改了算法、要加新报表，都靠它。
 *
 * 真实项目里，这个角色可能是 Axon 的 Event Processor、EventStoreDB 的订阅，或者一个消费 Kafka 的服务。
 */
@Component
public class Projector {
    private final EventStore store;
    private final List<Projection> projections;
    private final BlockingQueue<StoredEvent> queue = new LinkedBlockingQueue<>();
    private volatile long delayMs;
    private long position;

    public Projector(EventStore store, List<Projection> projections,
                     @Value("${app.projection-delay-ms}") long delayMs) {
        this.store = store;
        this.projections = projections;
        this.delayMs = delayMs;
        // 启动时先把历史事件全部回放一遍：读模型放在内存里，重启就丢了，但事件还在，所以随时能算回来
        rebuild();
        store.subscribe(queue::add);
        Thread worker = new Thread(this::loop, "projector");
        worker.setDaemon(true);
        worker.start();
    }

    private void loop() {
        while (true) {
            try {
                StoredEvent e = queue.take();
                if (delayMs > 0) {
                    Thread.sleep(delayMs);
                }
                handle(e);
            } catch (InterruptedException ie) {
                Thread.currentThread().interrupt();
                return;
            }
        }
    }

    private synchronized void handle(StoredEvent e) {
        if (e.seq() <= position) {
            return; // 已经处理过（比如重建时已经回放到了），跳过
        }
        projections.forEach(p -> p.apply(e));
        position = e.seq();
    }

    /** 清空所有读模型，从头回放全部事件 */
    public synchronized Map<String, Object> rebuild() {
        long start = System.nanoTime();
        projections.forEach(Projection::reset);
        position = 0;
        List<StoredEvent> all = store.readAll();
        for (StoredEvent e : all) {
            projections.forEach(p -> p.apply(e));
            position = e.seq();
        }
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("replayed", all.size());
        m.put("elapsedMs", Math.round((System.nanoTime() - start) / 1_000_000.0 * 10) / 10.0);
        m.put("projections", projections.stream().map(Projection::name).toList());
        return m;
    }

    public synchronized Map<String, Object> status() {
        Map<String, Object> m = new LinkedHashMap<>();
        long head = store.head();
        m.put("storeHead", head);
        m.put("projectedUpTo", position);
        m.put("lag", head - position);
        m.put("delayMs", delayMs);
        return m;
    }

    public void setDelayMs(long ms) {
        this.delayMs = ms;
    }

    /** 演示用：清空事件后，投影也从零开始 */
    public synchronized void resetAll() {
        queue.clear();
        projections.forEach(Projection::reset);
        position = 0;
    }
}
