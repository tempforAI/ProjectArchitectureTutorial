package com.example.order.domain;

/** 违反业务规则（不变量）时抛出。它说的是业务语言，比如「订单已支付，不能修改」。 */
public class DomainException extends RuntimeException {
    public DomainException(String message) {
        super(message);
    }
}
