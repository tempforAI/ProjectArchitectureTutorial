package com.example.dtx;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import java.util.Map;
import java.util.Set;

/** 所有 HTTP 接口，路径和字段与 Python 版完全一样 */
@RestController
public class ApiController {

    public record OrderRequest(long userId, int amount) {}

    public record SagaRequest(Long userId, Long productId, Integer quantity, Integer amount, String failAt) {}

    private final OutboxService outbox;
    private final PointsConsumer consumer;
    private final SagaOrchestrator saga;
    private final Dbs dbs;

    public ApiController(OutboxService outbox, PointsConsumer consumer, SagaOrchestrator saga, Dbs dbs) {
        this.outbox = outbox;
        this.consumer = consumer;
        this.saga = saga;
        this.dbs = dbs;
    }

    // ------------------------------------------------------------------ 本地消息表
    @PostMapping("/naive/orders")
    public ResponseEntity<?> naive(@RequestBody OrderRequest req, @RequestParam(defaultValue = "false") boolean failSend)
            throws Exception {
        try {
            return ResponseEntity.ok(outbox.createOrderNaive(req.userId(), req.amount(), failSend));
        } catch (OutboxService.SendFailed e) {
            return ResponseEntity.status(500).body(Map.of("message", e.getMessage()));
        }
    }

    @PostMapping("/outbox/orders")
    public ResponseEntity<?> outboxOrder(@RequestBody OrderRequest req) {
        return ResponseEntity.status(HttpStatus.CREATED).body(outbox.createOrderOutbox(req.userId(), req.amount()));
    }

    /** 切换投递任务的故障模式：ok 正常；fail 发不出去（Kafka 挂了）；duplicate 发出去了但没来得及标记，只发生一次 */
    @PostMapping("/admin/relay")
    public ResponseEntity<?> relayMode(@RequestParam String mode) {
        if (!Set.of("ok", "fail", "duplicate").contains(mode)) {
            return ResponseEntity.badRequest().body(Map.of("message", "mode 只能是 ok / fail / duplicate"));
        }
        outbox.setRelayMode(mode);
        return ResponseEntity.ok(Map.of("relayMode", mode));
    }

    @GetMapping("/outbox/state")
    public Map<String, Object> outboxState() {
        return outbox.state(consumer);
    }

    // ------------------------------------------------------------------ Saga
    @PostMapping("/saga/orders")
    public Map<String, Object> sagaOrder(@RequestBody SagaRequest r) {
        return saga.run(r.userId() == null ? 1 : r.userId(), r.productId() == null ? 100 : r.productId(),
                r.quantity() == null ? 1 : r.quantity(), r.amount() == null ? 100 : r.amount(),
                r.failAt() == null ? "none" : r.failAt());
    }

    @GetMapping("/saga/state")
    public Map<String, Object> sagaState() {
        return saga.state();
    }

    @PostMapping("/reset")
    public Map<String, Object> reset() {
        synchronized (outbox) {          // 和投递任务互斥，免得清表时它正在发
            dbs.initAll();
            outbox.setRelayMode("ok");
            consumer.reset();
        }
        return Map.of("message", "已清空");
    }
}
