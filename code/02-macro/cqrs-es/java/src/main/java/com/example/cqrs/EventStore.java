package com.example.cqrs;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.time.OffsetDateTime;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.function.Consumer;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Component;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;

/**
 * 事件存储：整个系统唯一的「真相」。
 *
 * 规矩只有三条：
 *   1. 只追加：新事件写在文件末尾，一行一个 JSON。
 *   2. 不修改、不删除：写错了也不改，而是再追加一个「更正」事件，就像会计记账。
 *   3. 追加时检查版本号：你以为订单现在是第 3 版，结果别人已经写到第 4 版了，就拒绝，
 *      这叫乐观并发控制，防止两个请求基于同一个旧状态做出互相矛盾的决定。
 *
 * 真实项目里，这个类可以换成 EventStoreDB，或者 PostgreSQL 里一张
 * (stream_id, version) 带唯一约束的表，或者交给 Axon Server。
 */
@Component
public class EventStore {
    private final Path file;
    private final ObjectMapper json;
    // 内存索引只是为了读得快；它完全可以从文件重新算出来
    private final List<StoredEvent> all = new ArrayList<>();
    private final Map<String, List<StoredEvent>> byOrder = new HashMap<>();
    private final List<Consumer<StoredEvent>> subscribers = new CopyOnWriteArrayList<>();
    private int orderCounter;

    public EventStore(@Value("${app.event-file}") String eventFile, ObjectMapper json) throws IOException {
        this.file = Path.of(eventFile);
        this.json = json;
        if (file.getParent() != null) {
            Files.createDirectories(file.getParent());
        }
        if (Files.exists(file)) {
            for (String line : Files.readAllLines(file, StandardCharsets.UTF_8)) {
                if (!line.isBlank()) {
                    index(json.readValue(line, StoredEvent.class));
                }
            }
        }
        orderCounter = byOrder.size();
    }

    /** 生成一个好认的订单号：ORD-1001、ORD-1002…… */
    public synchronized String nextOrderId() {
        orderCounter++;
        return "ORD-" + (1000 + orderCounter);
    }

    /**
     * 追加事件。expectedVersion 是调用方「以为」的当前版本。
     * 新订单的 expectedVersion 是 0。
     */
    public List<StoredEvent> append(String orderId, int expectedVersion, List<NewEvent> events) {
        List<StoredEvent> saved = new ArrayList<>();
        synchronized (this) {
            int current = byOrder.getOrDefault(orderId, List.of()).size();
            if (current != expectedVersion) {
                throw new ApiException(HttpStatus.CONFLICT, "版本冲突：你基于第 " + expectedVersion
                        + " 版做的决定，但订单 " + orderId + " 已经是第 " + current + " 版了，请重新读取后再试");
            }
            StringBuilder lines = new StringBuilder();
            for (NewEvent e : events) {
                current++;
                StoredEvent se = new StoredEvent(all.size() + saved.size() + 1, UUID.randomUUID().toString(),
                        orderId, current, e.type(), e.data(), OffsetDateTime.now().toString());
                saved.add(se);
                lines.append(toJson(se)).append('\n');
            }
            try {
                // 先落盘，再更新内存，再通知订阅者：顺序不能反
                Files.writeString(file, lines, StandardCharsets.UTF_8,
                        StandardOpenOption.CREATE, StandardOpenOption.APPEND, StandardOpenOption.SYNC);
            } catch (IOException ex) {
                throw new ApiException(HttpStatus.INTERNAL_SERVER_ERROR, "写事件文件失败：" + ex.getMessage());
            }
            saved.forEach(this::index);
        }
        // 通知放在锁外：投影慢一点也不会卡住写入
        for (StoredEvent se : saved) {
            subscribers.forEach(s -> s.accept(se));
        }
        return saved;
    }

    /** 读出某个订单的全部事件（按版本号排好） */
    public synchronized List<StoredEvent> load(String orderId) {
        return List.copyOf(byOrder.getOrDefault(orderId, List.of()));
    }

    /** 读出全部事件（按全局序号排好），重建投影时用 */
    public synchronized List<StoredEvent> readAll() {
        return List.copyOf(all);
    }

    public synchronized long head() {
        return all.size();
    }

    public void subscribe(Consumer<StoredEvent> subscriber) {
        subscribers.add(subscriber);
    }

    /** 只给演示用：清空全部事件。真实系统里永远不会有这个接口 */
    public synchronized void reset() throws IOException {
        Files.deleteIfExists(file);
        all.clear();
        byOrder.clear();
        orderCounter = 0;
    }

    private void index(StoredEvent e) {
        all.add(e);
        byOrder.computeIfAbsent(e.orderId(), k -> new ArrayList<>()).add(e);
    }

    private String toJson(StoredEvent e) {
        try {
            return json.writeValueAsString(e);
        } catch (JsonProcessingException ex) {
            throw new IllegalStateException(ex);
        }
    }
}
