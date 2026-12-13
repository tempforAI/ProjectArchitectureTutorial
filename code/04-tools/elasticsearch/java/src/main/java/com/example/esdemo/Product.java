package com.example.esdemo;

import java.util.List;

/** ES 里的一个商品文档（也是主库里一行数据的样子） */
public record Product(String title, String brand, String category, double price, int sales, List<String> tags) {
}
