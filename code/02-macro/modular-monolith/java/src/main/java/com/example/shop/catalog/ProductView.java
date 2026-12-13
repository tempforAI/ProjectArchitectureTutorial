package com.example.shop.catalog;

/** catalog 模块对外公开的商品信息（只读视图）。别的模块拿到的是它，而不是 catalog 的内部表结构 */
public record ProductView(long id, String name, int price) {}
