package com.example.order.client;

/** 调用别的服务失败：连不上、超时、对方返回 5xx。和「对方明确说不行」（4xx）要分开处理 */
public class RemoteCallException extends RuntimeException {
    public RemoteCallException(String message, Throwable cause) {
        super(message, cause);
    }
}
