package com.example.layered.domain;

/**
 * 业务异常。注意它不认识 HTTP 状态码，只说「是哪一类错误」：
 * 业务层不应该知道自己是被 HTTP 调用的，还是被定时任务、消息队列调用的。
 * 把「错误类型 → HTTP 状态码」的翻译交给 controller 层去做。
 */
public class BusinessException extends RuntimeException {
    public enum Kind { NOT_FOUND, INVALID, CONFLICT }

    private final Kind kind;

    public BusinessException(Kind kind, String message) {
        super(message);
        this.kind = kind;
    }

    public Kind kind() {
        return kind;
    }
}
