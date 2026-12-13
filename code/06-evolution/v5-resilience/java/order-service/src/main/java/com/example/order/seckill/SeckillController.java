package com.example.order.seckill;

import java.util.Map;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

/** v5 新增：秒杀的三个接口 + 落库消费者 */
@RestController
public class SeckillController {
    private final SeckillService seckill;
    private final ObjectMapper json = new ObjectMapper();

    public SeckillController(SeckillService seckill) {
        this.seckill = seckill;
    }

    public record GrabRequest(long userId, long productId) {
    }

    /** 秒杀开始前由运营调用：把库存预热进 Redis */
    @PostMapping("/admin/seckill/{productId}/warmup")
    public Map<String, Object> warmup(@PathVariable long productId) {
        return seckill.warmup(productId);
    }

    /** 抢购。返回 202 Accepted：请求收下了，订单还在生成 */
    @PostMapping("/seckill/orders")
    public ResponseEntity<Map<String, Object>> grab(@RequestBody GrabRequest req) {
        return ResponseEntity.status(HttpStatus.ACCEPTED).body(seckill.grab(req.userId(), req.productId()));
    }

    @GetMapping("/seckill/requests/{requestId}")
    public Map<String, Object> status(@PathVariable long requestId) {
        return seckill.status(requestId);
    }

    /**
     * 落库消费者。只有 1 个线程按顺序处理，数据库的压力是平稳的，不会被瞬间的几千个请求冲垮。
     * 消息堆在 Kafka 里排队，排得再长也不怕。
     */
    @KafkaListener(topics = "${shop.topic-seckill}", groupId = "${shop.group-prefix}seckill-persist")
    public void onMessage(String message) throws JsonProcessingException {
        JsonNode m = json.readTree(message);
        seckill.persist(m.get("requestId").asLong(), m.get("userId").asLong(), m.get("productId").asLong());
    }
}
