package com.example.inventory;

import org.springframework.http.HttpStatus;

/** 业务错误：带上 HTTP 状态码和给调用方看的说明 */
public class ApiException extends RuntimeException {
    private final HttpStatus status;

    public ApiException(HttpStatus status, String message) {
        super(message);
        this.status = status;
    }

    public HttpStatus getStatus() { return status; }
}
