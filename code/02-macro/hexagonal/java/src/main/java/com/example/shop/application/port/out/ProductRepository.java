package com.example.shop.application.port.out;

import com.example.shop.domain.Product;

import java.util.List;
import java.util.Optional;

/**
 * 出站端口（Driven Port）：业务核心「需要外界提供什么」。
 * 接口由业务核心定义、按业务的语言命名；实现（内存、H2、MySQL……）放在适配器里。
 * 这就是「依赖倒置」：不是业务依赖数据库，而是数据库适配器依赖业务定义的接口。
 */
public interface ProductRepository {
    Optional<Product> findById(long id);

    List<Product> findAll();
}
