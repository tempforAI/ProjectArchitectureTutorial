package com.example.cqrs;

import org.springframework.http.HttpStatus;

/** 业务异常：带上 HTTP 状态码，统一由 ErrorHandler 转成 {"detail": "..."}，和 Python 版格式一致 */
public class ApiException extends RuntimeException {
    private final HttpStatus status;

    public ApiException(HttpStatus status, String message) {
        super(message);
        this.status = status;
    }

    public HttpStatus status() {
        return status;
    }
}
