package com.example.monolith;

import org.springframework.http.HttpStatus;

/** 业务错误：带上 HTTP 状态码，统一转成 {"error": "..."} 返回 */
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
