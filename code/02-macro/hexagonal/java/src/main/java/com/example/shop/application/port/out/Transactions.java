package com.example.shop.application.port.out;

import java.util.function.Supplier;

/**
 * 出站端口：事务。
 * 「扣库存和写订单要一起成功」是业务要求，所以由业务核心声明事务边界；
 * 但事务怎么实现（内存加锁、数据库事务）是技术细节，交给适配器。
 * 这样业务核心就不需要 @Transactional，也就不依赖 Spring。
 */
public interface Transactions {
    <T> T inTransaction(Supplier<T> work);
}
