package com.example.layered.repository;

import com.example.layered.domain.Product;
import org.springframework.stereotype.Repository;

import java.util.*;

/**
 * 数据访问层：只负责「存」和「取」，不做任何业务判断。
 * 真实项目里这是一个 Spring Data JPA 接口（extends JpaRepository）或 MyBatis Mapper，背后是 MySQL 的 product 表。
 */
@Repository
public class ProductRepository {
    private final Map<Long, Product> table = new LinkedHashMap<>();

    public ProductRepository() {
        reset();
    }

    public void reset() {
        table.clear();
        table.put(1L, new Product(1, "机械键盘", 299));
        table.put(2L, new Product(2, "无线鼠标", 99));
        table.put(3L, new Product(3, "显示器", 1299));
    }

    public Optional<Product> findById(long id) {
        System.out.println("  [repository] SELECT * FROM product WHERE id = " + id);
        return Optional.ofNullable(table.get(id));
    }

    public List<Product> findAll() {
        return new ArrayList<>(table.values());
    }
}
