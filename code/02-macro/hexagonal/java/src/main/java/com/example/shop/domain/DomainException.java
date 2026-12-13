package com.example.shop.domain;

/**
 * 业务异常：只说「是哪一类问题」，不说 HTTP 状态码。
 * 翻译成 404 / 409 是 Web 适配器的事；换成命令行适配器，可能翻译成退出码。
 */
public class DomainException extends RuntimeException {
    public enum Kind { NOT_FOUND, INVALID, CONFLICT }

    private final Kind kind;

    public DomainException(Kind kind, String message) {
        super(message);
        this.kind = kind;
    }

    public Kind kind() {
        return kind;
    }
}
