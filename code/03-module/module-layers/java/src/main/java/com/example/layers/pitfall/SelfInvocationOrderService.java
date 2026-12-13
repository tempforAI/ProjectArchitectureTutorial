package com.example.layers.pitfall;

import com.example.layers.domain.DomainException;
import com.example.layers.domain.ProductRepository;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.Map;

/**
 * 反例：@Transactional 自调用失效。
 *
 * Spring 的事务靠代理实现：别的 Bean 调你时，先经过代理开事务，再进你的方法。
 * 但 deductAll() 里用 this.doDeduct() 调自己的方法，走的是对象本身，不经过代理，
 * 所以 doDeduct 上的 @Transactional 根本没生效，每条 UPDATE 各自自动提交。
 *
 * 结果：第一件扣成功、第二件库存不足抛异常，第一件已经扣掉的库存回不来了。
 * 测试 SelfInvocationPitfallTest 会把这个现象跑出来。
 *
 * 修法任选其一：把 @Transactional 挪到被外部调用的 deductAll 上；
 * 或者把 doDeduct 拆到另一个 Bean 里，让调用经过代理。
 */
@Service
public class SelfInvocationOrderService {
    private final ProductRepository products;

    public SelfInvocationOrderService(ProductRepository products) {
        this.products = products;
    }

    /** 外部调用的入口，没有 @Transactional。 */
    public void deductAll(Map<String, Integer> items) {
        this.doDeduct(items); // 自调用：绕过了代理
    }

    @Transactional
    public void doDeduct(Map<String, Integer> items) {
        items.forEach((sku, qty) -> {
            if (!products.deductStock(sku, qty)) {
                throw new DomainException("INSUFFICIENT_STOCK", sku + " 库存不足");
            }
        });
    }
}
