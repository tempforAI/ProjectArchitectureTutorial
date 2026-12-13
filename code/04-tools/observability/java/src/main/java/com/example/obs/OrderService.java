package com.example.obs;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;

import java.util.Map;
import java.util.UUID;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.atomic.AtomicInteger;

/**
 * 下单流程：查库存 → 扣款。两个步骤都是模拟的（sleep 一小会儿）。
 *
 * 这里演示可观测性三件套在代码里怎么写：
 *  - 指标（Metrics）：下单成功/失败计数器、正在处理的订单数；
 *  - 链路（Tracing）：每个步骤一个 span，在 Jaeger 里能看到一次下单分别在哪一步花了多久；
 *  - 日志（Logging）：普通的 log.info，traceId 会被框架自动带上，用来把日志和链路串起来。
 */
@Service
public class OrderService {

    private static final Logger log = LoggerFactory.getLogger(OrderService.class);

    private static final Map<String, Integer> PRICES = Map.of("1001", 299, "1002", 99);

    private final ObservationRegistry observations;
    private final Chaos chaos;
    private final Counter success;
    private final Counter failed;
    private final AtomicInteger inflight = new AtomicInteger();

    public OrderService(MeterRegistry meters, ObservationRegistry observations, Chaos chaos) {
        this.observations = observations;
        this.chaos = chaos;
        // 计数器：只增不减。Prometheus 里叫 orders_placed_total，用 rate() 算出每秒下单量。
        // 小坑：名字别以 created 结尾，created 在 OpenMetrics 格式里是保留后缀，会被吃掉
        this.success = Counter.builder("orders.placed").tag("result", "success")
                .description("创建订单的次数").register(meters);
        this.failed = Counter.builder("orders.placed").tag("result", "failed")
                .description("创建订单的次数").register(meters);
        // 仪表盘（Gauge）：可增可减的「当前值」。这里是「正在处理中的订单数」，堆积了说明下游慢了
        meters.gauge("orders.inflight", inflight);
    }

    public Map<String, Object> create(String sku, int qty, String userId) {
        inflight.incrementAndGet();
        try {
            Integer price = PRICES.get(sku);
            if (price == null) {
                failed.increment();
                // 日志里写清楚「谁、做什么、结果如何」，用键值对的形式，方便以后按字段搜索
                log.warn("order rejected: unknown sku, sku={} user={}", sku, userId);
                throw new OrderException(404, "unknown_sku");
            }

            // Observation 是 Micrometer 的统一埋点 API：一次调用，同时得到一个耗时指标（inventory_check_seconds）
            // 和一个链路 span（inventory.check），不用分别写两套代码
            Observation.createNotStarted("inventory.check", observations)
                    .lowCardinalityKeyValue("sku", sku)
                    .observe(() -> sleep(20, 40));

            boolean paid = Observation.createNotStarted("payment.charge", observations)
                    .observe(() -> {
                        sleep(30, 60);
                        if (chaos.slowMs() > 0) {
                            sleep(chaos.slowMs(), chaos.slowMs() + 1);
                        }
                        return ThreadLocalRandom.current().nextDouble() >= chaos.errorRate();
                    });

            if (!paid) {
                failed.increment();
                log.error("order failed: payment declined, sku={} qty={} user={}", sku, qty, userId);
                throw new OrderException(502, "payment_failed");
            }

            String orderId = UUID.randomUUID().toString().substring(0, 8);
            success.increment();
            log.info("order created, order_id={} sku={} qty={} amount={} user={}", orderId, sku, qty, price * qty, userId);
            return Map.of("order_id", orderId, "sku", sku, "qty", qty, "amount", price * qty, "lang", "java");
        } finally {
            inflight.decrementAndGet();
        }
    }

    private static void sleep(long fromMs, long toMs) {
        try {
            Thread.sleep(ThreadLocalRandom.current().nextLong(fromMs, toMs));
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }

    /** 业务异常：带上要返回的 HTTP 状态码 */
    public static class OrderException extends RuntimeException {
        final int status;

        OrderException(int status, String code) {
            super(code);
            this.status = status;
        }
    }
}
