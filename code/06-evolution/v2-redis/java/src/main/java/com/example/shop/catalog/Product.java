package com.example.shop.catalog;

import java.math.BigDecimal;

/** 商品（不含库存）。库存属于库存模块，商品模块不直接读写 inventory 表 */
public record Product(long id, String name, BigDecimal price, String description) {
}
