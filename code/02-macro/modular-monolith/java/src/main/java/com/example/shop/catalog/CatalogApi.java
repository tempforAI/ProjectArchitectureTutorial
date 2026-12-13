package com.example.shop.catalog;

import java.util.List;
import java.util.Optional;

/**
 * catalog 模块的公开接口：别的模块想要商品信息，只能通过它。
 * 放在模块根包里，所以是「公开」的；实现类放在 internal 子包里，别的模块看不见。
 */
public interface CatalogApi {
    Optional<ProductView> findProduct(long id);

    List<ProductView> listProducts();
}
