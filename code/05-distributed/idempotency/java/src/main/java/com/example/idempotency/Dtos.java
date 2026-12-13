package com.example.idempotency;

/** 请求体：和 Python 版字段完全一样 */
public final class Dtos {
    private Dtos() {}

    public record OrderRequest(long userId, long productId, double amount) {}

    public record PointsMessage(String messageId, long userId, long points) {}
}
