package com.example.redisdemo;

import org.springframework.http.HttpStatus;

/** 业务错误：带上 HTTP 状态码和要返回给调用方的详情 */
public class ApiException extends RuntimeException {
    private final HttpStatus status;
    private final Object detail;

    public ApiException(HttpStatus status, Object detail) {
        super(String.valueOf(detail));
        this.status = status;
        this.detail = detail;
    }

    public HttpStatus getStatus() { return status; }

    public Object getDetail() { return detail; }
}
