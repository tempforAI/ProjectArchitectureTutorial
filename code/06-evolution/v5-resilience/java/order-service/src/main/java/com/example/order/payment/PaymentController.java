package com.example.order.payment;

import java.math.BigDecimal;
import java.util.LinkedHashMap;
import java.util.Map;

import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class PaymentController {
    public record PaymentCallback(long orderId, String tradeNo, BigDecimal amount) {
    }

    private final PaymentService payments;

    public PaymentController(PaymentService payments) {
        this.payments = payments;
    }

    @PostMapping("/payments/callback")
    public Map<String, Object> callback(@RequestBody PaymentCallback cb) {
        long start = System.nanoTime();
        Map<String, Object> body = new LinkedHashMap<>(payments.handleCallback(cb.orderId(), cb.tradeNo(), cb.amount()));
        body.put("costMs", (System.nanoTime() - start) / 100_000 / 10.0);
        return body;
    }
}
