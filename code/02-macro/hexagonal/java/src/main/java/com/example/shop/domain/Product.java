package com.example.shop.domain;

/** 商品。domain 包里的类只用 Java 标准库：没有 Spring 注解，没有 SQL，没有 HTTP */
public record Product(long id, String name, int price) {}
