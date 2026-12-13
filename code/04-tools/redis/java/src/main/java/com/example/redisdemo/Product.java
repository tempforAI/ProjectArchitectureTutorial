package com.example.redisdemo;

/** 商品。record 是 Java 16+ 的简洁写法，相当于一个只读的数据类。 */
public record Product(long id, String name, double price) {}
