package com.example.layered.domain;

/** 商品。价格用整数「元」是为了让例子简单，真实项目请用「分」或 BigDecimal */
public record Product(long id, String name, int price) {}
