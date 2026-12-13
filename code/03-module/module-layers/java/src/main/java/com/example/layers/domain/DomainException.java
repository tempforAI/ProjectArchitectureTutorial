package com.example.layers.domain;

/**
 * 业务规则被违反。带一个稳定的 code，web 层据此转成 422，前端据此显示文案。
 * 它不继承任何 Spring 或 HTTP 的类：领域层不该知道自己被谁调用。
 */
public class DomainException extends RuntimeException {
    private final String code;

    public DomainException(String code, String message) {
        super(message);
        this.code = code;
    }

    public String code() {
        return code;
    }
}
