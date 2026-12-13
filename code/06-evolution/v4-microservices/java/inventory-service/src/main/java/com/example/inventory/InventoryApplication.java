package com.example.inventory;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

/**
 * 库存服务：从单体里拆出来的第二个服务（第一个是商品服务）。
 * 它只管一件事：每件商品还剩多少。有自己的数据库，别的服务不能直接读写它的表，只能调它的接口。
 */
@SpringBootApplication
public class InventoryApplication {
    public static void main(String[] args) {
        SpringApplication.run(InventoryApplication.class, args);
    }
}
