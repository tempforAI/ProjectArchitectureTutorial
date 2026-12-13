package com.example.layers.domain;

import java.util.Optional;

/**
 * 仓储接口放在领域层，实现放在 infrastructure。
 * 这样领域层只说「我需要什么」，不关心是 JDBC、JPA 还是内存 Map。
 */
public interface ProductRepository {
    Optional<Product> findBySku(String sku);

    /** 原子扣减：库存够就扣并返回 true，不够返回 false，不会扣成负数。 */
    boolean deductStock(String sku, int quantity);
}
