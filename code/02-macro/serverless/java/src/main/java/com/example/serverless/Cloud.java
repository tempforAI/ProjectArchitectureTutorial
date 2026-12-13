package com.example.serverless;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;

import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.SerializationFeature;

/**
 * 模拟「云上的托管服务」：一张键值表（相当于 DynamoDB / 表格存储）和消息队列（相当于 SQS / 消息服务 MNS）。
 *
 * 为什么函数不能把数据存在自己的内存里？
 * 因为函数实例随时会被平台回收，也可能同时有好几个实例在跑，每个实例的内存互不相通。
 * 所以 Serverless 里，凡是要「留下来」的东西，都要放到函数外面的托管服务里。
 *
 * 它们是 static 的：不属于任何一个函数实例，所有实例共用，就像云上的服务一样。
 */
public final class Cloud {
    private static final Object LOCK = new Object();
    private static final ObjectMapper JSON = new ObjectMapper().enable(SerializationFeature.INDENT_OUTPUT);
    private static final Map<String, List<Map<String, Object>>> QUEUES = new LinkedHashMap<>();

    private Cloud() {
    }

    static Path dataDir() {
        String dir = System.getenv("DATA_DIR");
        return Path.of(dir != null ? dir : "data");
    }

    // ------------------------------------------------------------------ 表

    public static void put(String table, String key, Map<String, Object> item) {
        synchronized (LOCK) {
            Map<String, Object> data = load(table);
            data.put(key, item);
            try {
                Files.createDirectories(dataDir());
                JSON.writeValue(dataDir().resolve(table + ".json").toFile(), data);
            } catch (IOException e) {
                throw new IllegalStateException(e);
            }
        }
    }

    @SuppressWarnings("unchecked")
    public static List<Map<String, Object>> scan(String table) {
        synchronized (LOCK) {
            List<Map<String, Object>> rows = new ArrayList<>();
            load(table).values().forEach(v -> rows.add((Map<String, Object>) v));
            return rows;
        }
    }

    private static Map<String, Object> load(String table) {
        Path p = dataDir().resolve(table + ".json");
        if (!Files.exists(p)) {
            return new LinkedHashMap<>();
        }
        try {
            return JSON.readValue(p.toFile(), new TypeReference<LinkedHashMap<String, Object>>() {});
        } catch (IOException e) {
            throw new IllegalStateException(e);
        }
    }

    // ------------------------------------------------------------------ 队列

    /** 往队列里放一条消息。消息会被平台攒成一批，触发订阅了这个队列的函数 */
    public static void send(String queue, Map<String, Object> body) {
        synchronized (LOCK) {
            Map<String, Object> record = new LinkedHashMap<>();
            record.put("messageId", UUID.randomUUID().toString().substring(0, 8));
            try {
                record.put("body", new ObjectMapper().writeValueAsString(body));
            } catch (IOException e) {
                throw new IllegalStateException(e);
            }
            QUEUES.computeIfAbsent(queue, k -> new ArrayList<>()).add(record);
        }
    }

    /** 平台从队列里取一批消息（最多 max 条）交给函数 */
    public static List<Map<String, Object>> take(String queue, int max) {
        synchronized (LOCK) {
            List<Map<String, Object>> q = QUEUES.computeIfAbsent(queue, k -> new ArrayList<>());
            List<Map<String, Object>> batch = new ArrayList<>(q.subList(0, Math.min(max, q.size())));
            q.subList(0, batch.size()).clear();
            return batch;
        }
    }

    /** 处理失败的消息放回队列，等下次重试 */
    public static void putBack(String queue, List<Map<String, Object>> records) {
        synchronized (LOCK) {
            QUEUES.computeIfAbsent(queue, k -> new ArrayList<>()).addAll(records);
        }
    }

    public static int size(String queue) {
        synchronized (LOCK) {
            return QUEUES.getOrDefault(queue, List.of()).size();
        }
    }

    public static void reset() throws IOException {
        synchronized (LOCK) {
            QUEUES.clear();
            if (Files.isDirectory(dataDir())) {
                try (var files = Files.list(dataDir())) {
                    for (Path p : files.filter(f -> f.toString().endsWith(".json")).toList()) {
                        Files.delete(p);
                    }
                }
            }
        }
    }
}
