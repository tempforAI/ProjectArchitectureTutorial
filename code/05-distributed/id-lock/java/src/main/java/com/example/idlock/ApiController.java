package com.example.idlock;

import org.apache.curator.framework.CuratorFramework;
import org.apache.zookeeper.CreateMode;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * 5.6 分布式 ID 与分布式锁（Java 版），接口和 Python 版一一对应：
 *   GET  /ids/snowflake?count=5    雪花算法发号（workerId 启动时从 ZooKeeper 顺序节点领）
 *   GET  /ids/segment?count=25     号段模式发号（leaf_alloc 表）
 *   POST /reset                    库存重置为 10，号段表清零
 *   POST /stock/buy?lock=none|redis|zk
 *   GET  /stock
 *   POST /lock/expire-demo?safe=true|false&watchdog=true|false
 */
@RestController
public class ApiController {
    static final String DEMO_LOCK_KEY = "java:lock:demo";

    private final Snowflake snowflake;
    private final String workerNode;
    private final SegmentIdGenerator segments;
    private final StockService stock;
    private final StringRedisTemplate redis;

    public ApiController(CuratorFramework curator, SegmentIdGenerator segments, StockService stock,
                         StringRedisTemplate redis) throws Exception {
        // 雪花算法的 workerId：在 ZooKeeper 上建一个「临时顺序节点」，用 ZooKeeper 分配的序号当 workerId。
        // 每个运行中的实例序号都不同；实例挂了，临时节点自动消失
        this.workerNode = curator.create().creatingParentsIfNeeded()
                .withMode(CreateMode.EPHEMERAL_SEQUENTIAL).forPath("/id-lock/java-workers/worker-");
        this.snowflake = new Snowflake(Long.parseLong(workerNode.substring(workerNode.lastIndexOf('-') + 1)) % 1024);
        this.segments = segments;
        this.stock = stock;
        this.redis = redis;
    }

    @GetMapping("/ids/snowflake")
    public Map<String, Object> snowflakeIds(@RequestParam(defaultValue = "5") int count) {
        List<Map<String, Object>> ids = new ArrayList<>();
        for (int i = 0; i < count; i++) ids.add(Snowflake.decode(snowflake.nextId()));
        var m = new LinkedHashMap<String, Object>();
        m.put("workerId", snowflake.workerId());
        m.put("workerIdFrom", "ZooKeeper 临时顺序节点 " + workerNode);
        m.put("ids", ids);
        return m;
    }

    @GetMapping("/ids/segment")
    public Map<String, Object> segmentIds(@RequestParam(defaultValue = "25") int count) {
        List<Long> ids = new ArrayList<>();
        for (int i = 0; i < count; i++) ids.add(segments.nextId());
        return Map.of("ids", ids, "dbCalls", segments.dbCalls());
    }

    @PostMapping("/reset")
    public Map<String, Object> reset() {
        stock.reset();
        redis.delete(DEMO_LOCK_KEY);
        segments.reset();
        return Map.of("stock", 10, "sold", 0);
    }

    @GetMapping("/stock")
    public Map<String, Object> stock() {
        return Map.of("stock", stock.stock(), "sold", stock.sold());
    }

    @PostMapping("/stock/buy")
    public ResponseEntity<?> buy(@RequestParam(defaultValue = "none") String lock) throws Exception {
        Boolean ok = switch (lock) {
            case "none" -> stock.buyWithoutLock();
            case "redis" -> stock.buyWithRedisson();
            case "zk" -> stock.buyWithZooKeeper();
            default -> throw new IllegalArgumentException("lock 只能是 none / redis / zk");
        };
        if (ok == null) return ResponseEntity.status(409).body(Map.of("ok", false, "message", "没抢到锁，稍后再试"));
        return ResponseEntity.ok(Map.of("ok", ok, "message", ok ? "抢购成功" : "卖完了"));
    }

    @ExceptionHandler(IllegalArgumentException.class)
    public ResponseEntity<?> badRequest(IllegalArgumentException e) {
        return ResponseEntity.badRequest().body(Map.of("message", e.getMessage()));
    }

    /**
     * 时间线（毫秒）：A 加锁，过期时间 1000，但要干 1500；1200 时 B 来加锁；1500 时 A 释放；1600 时 C 来加锁。
     * safe=false：A 用 DEL 释放；safe=true：A 用 Lua 脚本比对令牌再删。watchdog=true：A 的锁有看门狗续期。
     */
    @PostMapping("/lock/expire-demo")
    public Map<String, Object> expireDemo(@RequestParam(defaultValue = "true") boolean safe,
                                          @RequestParam(defaultValue = "false") boolean watchdog) throws InterruptedException {
        redis.delete(DEMO_LOCK_KEY);
        List<String> events = new ArrayList<>();
        long t0 = System.currentTimeMillis();

        RedisLock a = new RedisLock(redis, DEMO_LOCK_KEY, 1000, watchdog);
        a.tryLock(0);
        events.add("   0 ms  A 加锁成功，过期时间 1000 ms，开始干活，要干 1500 ms" + (watchdog ? "；看门狗每 333 ms 续期一次" : ""));

        waitUntil(t0, 1100);
        events.add("1100 ms  A 还在干活，" + (Boolean.TRUE.equals(redis.hasKey(DEMO_LOCK_KEY))
                ? "锁还在：看门狗一直在续期" : "锁已经过期，被 Redis 自动删了"));

        waitUntil(t0, 1200);
        RedisLock b = new RedisLock(redis, DEMO_LOCK_KEY, 1000, true);
        boolean bHeld = b.tryLock(0);
        events.add("1200 ms  B 加锁" + (bHeld ? "成功" : "失败，锁还在 A 手里"));

        waitUntil(t0, 1500);
        if (safe) {
            boolean released = a.unlock();
            events.add("1500 ms  A 干完活，用 Lua 脚本释放：" + (released ? "锁是自己的，删除成功" : "锁的值不是自己的令牌，不删"));
        } else {
            a.unsafeUnlock();
            events.add("1500 ms  A 干完活，用 DEL 释放：" + (bHeld ? "删掉的其实是 B 的锁！" : "删除成功"));
        }

        waitUntil(t0, 1600);
        RedisLock c = new RedisLock(redis, DEMO_LOCK_KEY, 1000, true);
        boolean cHeld = c.tryLock(0);
        if (cHeld && bHeld) events.add("1600 ms  C 加锁成功：B 和 C 同时以为自己拿着锁！");
        else if (cHeld) events.add("1600 ms  C 加锁成功（A 已经正常释放）");
        else events.add("1600 ms  C 加锁失败，锁还在 B 手里");

        if (bHeld) b.unlock();
        if (cHeld) c.unlock();
        redis.delete(DEMO_LOCK_KEY);
        var m = new LinkedHashMap<String, Object>();
        m.put("events", events);
        m.put("twoHolders", bHeld && cHeld);
        m.put("aLostLockWhileWorking", bHeld);
        return m;
    }

    private static void waitUntil(long t0, long ms) throws InterruptedException {
        long sleep = t0 + ms - System.currentTimeMillis();
        if (sleep > 0) Thread.sleep(sleep);
    }
}
