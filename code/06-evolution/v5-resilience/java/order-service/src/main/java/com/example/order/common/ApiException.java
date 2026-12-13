package com.example.order.common;

import org.springframework.http.HttpStatus;

/** 业务错误：带一个 HTTP 状态码和一句给人看的中文说明 */
public class ApiException extends RuntimeException {
    private final HttpStatus status;

    public ApiException(HttpStatus status, String message) {
        super(message);
        this.status = status;
    }

    public HttpStatus getStatus() {
        return status;
    }
}
