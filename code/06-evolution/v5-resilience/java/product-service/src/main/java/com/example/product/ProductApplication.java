package com.example.product;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

/**
 * 商品服务：管商品的名称、价格、描述。读多写少，将来大促时要扩到很多台，所以单独拆出来。
 * （v2 的 Redis 商品缓存应该跟着它走；示例为了聚焦「拆分」本身，这一版先省略了缓存。）
 */
@SpringBootApplication
public class ProductApplication {
    public static void main(String[] args) {
        SpringApplication.run(ProductApplication.class, args);
    }
}
