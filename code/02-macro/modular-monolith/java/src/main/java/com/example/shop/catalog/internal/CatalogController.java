package com.example.shop.catalog.internal;

import com.example.shop.catalog.CatalogApi;
import com.example.shop.catalog.ProductView;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.List;

/** 每个模块自带自己的 HTTP 接口：模块是一个「竖着切」的完整业务单元，从接口到表都在里面 */
@RestController
class CatalogController {
    private final CatalogApi catalog;

    CatalogController(CatalogApi catalog) {
        this.catalog = catalog;
    }

    @GetMapping("/products")
    List<ProductView> products() {
        return catalog.listProducts();
    }
}
