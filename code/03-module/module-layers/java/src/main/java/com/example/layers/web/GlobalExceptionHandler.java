package com.example.layers.web;

import com.example.layers.application.OrderNotFoundException;
import com.example.layers.domain.DomainException;
import com.example.layers.web.dto.ErrorResponse;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestControllerAdvice;

import java.util.List;

/**
 * 「异常怎么变成 HTTP 状态码」是 web 层的事，集中在这里。
 * 领域层只管抛 DomainException，完全不知道 400、422 这些数字。
 */
@RestControllerAdvice
public class GlobalExceptionHandler {

    /** 格式不对：客户端传错了，400。 */
    @ExceptionHandler(MethodArgumentNotValidException.class)
    @ResponseStatus(HttpStatus.BAD_REQUEST)
    public ErrorResponse invalid(MethodArgumentNotValidException e) {
        List<String> fields = e.getBindingResult().getFieldErrors().stream()
                .map(f -> f.getField() + ": " + f.getDefaultMessage())
                .sorted()
                .toList();
        return new ErrorResponse("INVALID_REQUEST", "请求格式不对", fields);
    }

    /** 格式对但业务不允许：422，前端拿 code 决定提示什么。 */
    @ExceptionHandler(DomainException.class)
    @ResponseStatus(HttpStatus.UNPROCESSABLE_ENTITY)
    public ErrorResponse domain(DomainException e) {
        return new ErrorResponse(e.code(), e.getMessage(), List.of());
    }

    @ExceptionHandler(OrderNotFoundException.class)
    @ResponseStatus(HttpStatus.NOT_FOUND)
    public ErrorResponse notFound(OrderNotFoundException e) {
        return new ErrorResponse("ORDER_NOT_FOUND", e.getMessage(), List.of());
    }
}
