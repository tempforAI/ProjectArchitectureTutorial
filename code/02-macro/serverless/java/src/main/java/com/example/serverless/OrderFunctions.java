package com.example.serverless;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Function;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;

/**
 * 三个函数，用 Spring Cloud Function 的写法：每个函数就是一个 java.util.function.Function Bean。
 *
 * 输入输出都用 Map，因为函数平台给你的 event 本来就是一段 JSON：
 *   HTTP 触发：API 网关的事件（body 是字符串）
 *   队列触发：{"Records": [...]}
 *   定时触发：{"source": "aws.events", "detail-type": "Scheduled Event", ...}
 *
 * 业务代码里没有任何 AWS 或阿里云的类，所以同一份代码可以跑在 AWS Lambda、阿里云函数计算、
 * Knative，甚至普通的 Spring Boot Web 应用里，换的只是外面那层适配器。
 */
@Configuration(proxyBeanMethods = false)
public class OrderFunctions {
    private static final Map<Integer, Object[]> CATALOG = Map.of(
            1, new Object[]{"机械键盘", 399}, 2, new Object[]{"无线鼠标", 129}, 3, new Object[]{"显示器", 1299});

    private final ObjectMapper json = new ObjectMapper();
    // 实例级的状态：同一个实例（同一个 Spring 容器）里会一直保留，换个实例就从 0 开始
    private final AtomicInteger invocations = new AtomicInteger();

    /** 函数一：下单（HTTP 触发） */
    @Bean
    public Function<Map<String, Object>, Map<String, Object>> createOrder(SlowClient client) {
        return event -> {
            int n = invocations.incrementAndGet();
            Map<String, Object> req;
            int productId;
            int quantity;
            try {
                String body = (String) event.get("body");
                req = json.readValue(body == null ? "{}" : body, Map.class);
                productId = ((Number) req.get("productId")).intValue();
                quantity = req.get("quantity") == null ? 1 : ((Number) req.get("quantity")).intValue();
            } catch (JsonProcessingException | RuntimeException e) {
                return response(400, Map.of("detail", "请求格式不对，需要 productId、quantity、phone"));
            }
            Object[] product = CATALOG.get(productId);
            if (product == null || quantity <= 0) {
                return response(422, Map.of("detail", "商品 " + productId + " 不存在或数量不对"));
            }
            sleep(20); // 模拟业务处理耗时

            Map<String, Object> order = new LinkedHashMap<>();
            order.put("orderId", "ORD-" + UUID.randomUUID().toString().substring(0, 6).toUpperCase());
            order.put("productId", productId);
            order.put("name", product[0]);
            order.put("quantity", quantity);
            order.put("total", (Integer) product[1] * quantity);
            order.put("phone", String.valueOf(req.getOrDefault("phone", "")));
            // 状态必须放在函数外面：实例随时会被回收，内存里的东西靠不住
            Cloud.put("orders", (String) order.get("orderId"), order);
            // 发短信这种慢事不在这里做：丢进队列，由另一个函数异步处理
            Cloud.send("order-sms", Map.of("orderId", order.get("orderId"), "phone", order.get("phone"),
                    "total", order.get("total")));

            Map<String, Object> out = new LinkedHashMap<>(order);
            out.put("invocationsInThisInstance", n);
            return response(201, out);
        };
    }

    /**
     * 函数二：发下单短信（队列触发）。
     * 一批里有一条失败，不要抛异常（那样整批都会重试，已经发过的用户会收到第二条），
     * 而是返回 batchItemFailures，只让平台重试失败的那几条。
     */
    @Bean
    @SuppressWarnings("unchecked")
    public Function<Map<String, Object>, Map<String, Object>> sendOrderSms() {
        return event -> {
            List<Map<String, Object>> failures = new ArrayList<>();
            for (Map<String, Object> record : (List<Map<String, Object>>) event.getOrDefault("Records", List.of())) {
                Map<String, Object> msg;
                try {
                    msg = json.readValue((String) record.get("body"), Map.class);
                } catch (JsonProcessingException e) {
                    failures.add(Map.of("itemIdentifier", record.get("messageId")));
                    continue;
                }
                String phone = String.valueOf(msg.get("phone"));
                if (!phone.matches("1\\d{10}")) {
                    System.out.printf("    [短信] ✗ %s 手机号 '%s' 不对，标记为失败%n", msg.get("orderId"), phone);
                    failures.add(Map.of("itemIdentifier", record.get("messageId")));
                    continue;
                }
                sleep(50); // 模拟调用短信平台
                System.out.printf("    [短信] ✓ 给 %s****%s 发送：订单 %s 已下单，共 %s 元%n",
                        phone.substring(0, 3), phone.substring(7), msg.get("orderId"), msg.get("total"));
            }
            return Map.of("batchItemFailures", failures);
        };
    }

    /** 函数三：每日销售日报（定时触发）。一天只跑一次、一次几秒钟，这是 Serverless 最划算的场景 */
    @Bean
    public Function<Map<String, Object>, Map<String, Object>> dailyReport() {
        return event -> {
            List<Map<String, Object>> rows = Cloud.scan("orders");
            Map<String, Integer> byProduct = new LinkedHashMap<>();
            long revenue = 0;
            for (Map<String, Object> o : rows) {
                byProduct.merge((String) o.get("name"), ((Number) o.get("quantity")).intValue(), Integer::sum);
                revenue += ((Number) o.get("total")).longValue();
            }
            Map.Entry<String, Integer> top = byProduct.entrySet().stream()
                    .max(Map.Entry.comparingByValue()).orElse(Map.entry("无", 0));
            Map<String, Object> report = new LinkedHashMap<>();
            report.put("time", event.get("time"));
            report.put("orders", rows.size());
            report.put("revenue", revenue);
            Map<String, Object> topProduct = new LinkedHashMap<>();
            topProduct.put("name", top.getKey());
            topProduct.put("quantity", top.getValue());
            report.put("topProduct", topProduct);
            System.out.println("    [日报] " + report);
            return report;
        };
    }

    /** API 网关要求的返回格式：statusCode + headers + body（字符串） */
    private Map<String, Object> response(int status, Map<String, Object> body) {
        try {
            Map<String, Object> r = new LinkedHashMap<>();
            r.put("statusCode", status);
            r.put("headers", Map.of("Content-Type", "application/json"));
            r.put("body", json.writeValueAsString(body));
            return r;
        } catch (JsonProcessingException e) {
            throw new IllegalStateException(e);
        }
    }

    private static void sleep(long ms) {
        try {
            Thread.sleep(ms);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }
}
