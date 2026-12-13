package com.example.shop.payment;

import java.math.BigDecimal;
import java.util.LinkedHashMap;
import java.util.Map;

import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class PaymentController {
    /** 支付平台回调的内容：哪个订单、平台流水号、实际付了多少钱 */
    public record PaymentCallback(long orderId, String tradeNo, BigDecimal amount) {
    }

    private final PaymentService payments;

    public PaymentController(PaymentService payments) {
        this.payments = payments;
    }

    @PostMapping("/payments/callback")
    public Map<String, Object> callback(@RequestBody PaymentCallback cb,
                                        @RequestParam(defaultValue = "async") String mode) {
        long start = System.nanoTime();
        Map<String, Object> body = new LinkedHashMap<>(
                payments.handleCallback(cb.orderId(), cb.tradeNo(), cb.amount(), "sync".equals(mode)));
        body.put("costMs", (System.nanoTime() - start) / 100_000 / 10.0);
        return body;
    }
}
