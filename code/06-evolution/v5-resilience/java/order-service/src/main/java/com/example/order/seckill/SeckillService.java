package com.example.order.seckill;

import java.sql.Timestamp;
import java.time.Duration;
import java.time.LocalDateTime;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.DefaultRedisScript;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.support.TransactionTemplate;

import com.example.order.client.InventoryClient;
import com.example.order.client.ProductClient;
import com.example.order.common.ApiException;
import com.example.order.order.Order;
import com.example.order.order.OrderService;
import com.fasterxml.jackson.databind.ObjectMapper;

/**
 * v5 新增：秒杀。
 *
 * 普通下单是「同步扣库存 + 建单」，每单都要打到库存服务的数据库，同一行库存被几千个请求抢行锁，排长队。
 * 秒杀换一种做法，把一个请求拆成两段：
 *   前半段（同步，几毫秒）：在 Redis 里用一段 Lua 脚本判断「还有没有、这个人抢过没有」，有就扣一个名额，
 *                          发一条消息到 Kafka，立刻告诉用户「抢到了，正在生成订单」。
 *   后半段（异步，按数据库能承受的速度）：消费者从 Kafka 里一条条取出来，调库存服务真正扣减，建订单。
 * 一万个人来抢 50 件，只有 50 条消息会进 Kafka，数据库只感受到 50 次写入。这就是「削峰」。
 */
@Service
public class SeckillService {
    private static final Logger log = LoggerFactory.getLogger(SeckillService.class);

    /**
     * 整段脚本在 Redis 里一次执行完，中间不会插进别的命令，所以「判断 + 扣减 + 记人」是原子的，不会超卖。
     * 返回：1 抢到；0 抢光了；-1 这个人抢过了；-2 秒杀还没开始（没预热）
     */
    private static final DefaultRedisScript<Long> GRAB = new DefaultRedisScript<>("""
            local stock = redis.call('GET', KEYS[1])
            if not stock then return -2 end
            if redis.call('SISMEMBER', KEYS[2], ARGV[1]) == 1 then return -1 end
            if tonumber(stock) <= 0 then return 0 end
            redis.call('DECR', KEYS[1])
            redis.call('SADD', KEYS[2], ARGV[1])
            return 1
            """, Long.class);

    private final StringRedisTemplate redis;
    private final KafkaTemplate<String, String> kafka;
    private final JdbcTemplate jdbc;
    private final TransactionTemplate tx;
    private final OrderService orders;
    private final ProductClient products;
    private final InventoryClient inventory;
    private final String topic;
    private final ObjectMapper json = new ObjectMapper();
    private final AtomicLong accepted = new AtomicLong();
    private final AtomicLong persisted = new AtomicLong();

    public SeckillService(StringRedisTemplate redis, KafkaTemplate<String, String> kafka, JdbcTemplate jdbc,
                          TransactionTemplate tx, OrderService orders, ProductClient products,
                          InventoryClient inventory, @Value("${shop.topic-seckill}") String topic) {
        this.redis = redis;
        this.kafka = kafka;
        this.jdbc = jdbc;
        this.tx = tx;
        this.orders = orders;
        this.products = products;
        this.inventory = inventory;
        this.topic = topic;
    }

    private static String stockKey(long productId) {
        return "seckill:" + productId + ":stock";
    }

    private static String usersKey(long productId) {
        return "seckill:" + productId + ":users";
    }

    /** 秒杀开始前预热：从库存服务读出真实库存，作为 Redis 里的名额数 */
    public Map<String, Object> warmup(long productId) {
        int stock = inventory.stockOf(productId);
        redis.opsForValue().set(stockKey(productId), String.valueOf(stock));
        redis.delete(usersKey(productId));
        return Map.of("productId", productId, "seckillStock", stock);
    }

    /** 前半段：抢名额。全程只碰 Redis 和 Kafka，不碰数据库 */
    public Map<String, Object> grab(long userId, long productId) {
        Long r = redis.execute(GRAB, List.of(stockKey(productId), usersKey(productId)), String.valueOf(userId));
        if (r == null || r == -2) {
            throw new ApiException(HttpStatus.BAD_REQUEST, "秒杀还没开始");
        }
        if (r == -1) {
            throw new ApiException(HttpStatus.CONFLICT, "每人限购一件，你已经抢到过了");
        }
        if (r == 0) {
            throw new ApiException(HttpStatus.CONFLICT, "已抢光");
        }
        long requestId = redis.opsForValue().increment("seckill:request-id");
        try {
            String msg = json.writeValueAsString(Map.of("requestId", requestId, "userId", userId, "productId", productId));
            redis.opsForValue().set("seckill:request:" + requestId, "QUEUED", Duration.ofHours(1));
            kafka.send(topic, String.valueOf(requestId), msg).get(5, TimeUnit.SECONDS);
        } catch (Exception e) {
            // 消息没发出去：把名额还回 Redis，让这个人可以重试。否则这件商品就凭空少了一件
            redis.opsForValue().increment(stockKey(productId));
            redis.opsForSet().remove(usersKey(productId), String.valueOf(userId));
            redis.delete("seckill:request:" + requestId);
            throw new ApiException(HttpStatus.SERVICE_UNAVAILABLE, "系统繁忙，请重试");
        }
        accepted.incrementAndGet();
        return Map.of("requestId", requestId, "status", "QUEUED", "message", "抢到了，正在生成订单");
    }

    /**
     * 后半段：消费者建订单。一条消息可能被投递多次，所以每一步都要幂等：
     *   1. seckill_request 表以请求号为主键，重复消息插不进来，直接拿到上次建的订单号；
     *   2. 库存服务的扣减以订单号幂等；
     *   3. 订单状态用 WHERE status = 'PENDING' 条件更新。
     * 任何一步因为远程调用失败抛异常，Kafka 消费者会每秒重试（见 KafkaConfig），重试时从中断的地方接着做。
     */
    public void persist(long requestId, long userId, long productId) {
        Long orderId = orderIdOf(requestId);
        if (orderId == null) {
            ProductClient.ProductInfo p = products.get(productId);
            try {
                orderId = tx.execute(s -> {
                    long id = orders.insertPending(userId, p, 1, p.price());
                    jdbc.update("INSERT INTO seckill_request (request_id, order_id, created_at) VALUES (?, ?, ?)",
                            requestId, id, Timestamp.valueOf(LocalDateTime.now()));
                    return id;
                });
            } catch (DuplicateKeyException e) {
                orderId = orderIdOf(requestId);       // 并发的重复消息，另一个已经建好了
            }
        }
        Order o = orders.find(orderId).orElseThrow();
        if (!"PENDING".equals(o.status())) {
            return;                                   // 这条消息之前已经处理完了
        }
        try {
            inventory.deduct(orderId, productId, 1);
            orders.markUnpaid(orderId);
            persisted.incrementAndGet();
        } catch (ApiException e) {
            // Redis 名额和数据库库存对不上（比如秒杀期间有人走普通下单买走了几件）。以数据库为准，取消这一单
            orders.cancel(orderId, "秒杀落库时" + e.getMessage());
            log.warn("秒杀请求 {} 落库失败：{}", requestId, e.getMessage());
        }
    }

    private Long orderIdOf(long requestId) {
        List<Long> ids = jdbc.queryForList("SELECT order_id FROM seckill_request WHERE request_id = ?", Long.class,
                requestId);
        return ids.isEmpty() ? null : ids.get(0);
    }

    /** 用户拿着请求号来问「我的订单好了没」 */
    public Map<String, Object> status(long requestId) {
        Long orderId = orderIdOf(requestId);
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("requestId", requestId);
        if (orderId != null) {
            Order o = orders.find(orderId).orElseThrow();
            body.put("status", "PENDING".equals(o.status()) ? "QUEUED" : o.status());
            body.put("orderId", orderId);
            return body;
        }
        if (Boolean.TRUE.equals(redis.hasKey("seckill:request:" + requestId))) {
            body.put("status", "QUEUED");
            return body;
        }
        throw new ApiException(HttpStatus.NOT_FOUND, "没有这个秒杀请求");
    }

    public Map<String, Object> stats() {
        return Map.of("accepted", accepted.get(), "persisted", persisted.get());
    }
}
