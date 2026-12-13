package com.example.order.order;

import java.math.BigDecimal;
import java.time.LocalDateTime;

public record Order(long id, long userId, long productId, int quantity, BigDecimal amount, String status,
                    String tradeNo, LocalDateTime createdAt, LocalDateTime paidAt) {
}
