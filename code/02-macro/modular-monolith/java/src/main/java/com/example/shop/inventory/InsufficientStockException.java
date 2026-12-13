package com.example.shop.inventory;

/** 公开的异常类型也是模块 API 的一部分 */
public class InsufficientStockException extends RuntimeException {
    public InsufficientStockException(long productId, int left) {
        super("库存不足：商品 " + productId + " 只剩 " + left + " 件");
    }
}
