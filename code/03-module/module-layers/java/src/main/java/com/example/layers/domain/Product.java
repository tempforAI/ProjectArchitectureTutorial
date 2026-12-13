package com.example.layers.domain;

/** 下单时读到的商品快照。库存不放在这里扣，扣库存要靠数据库的原子更新，见 ProductRepository。 */
public record Product(String sku, String name, long priceCents) {
}
