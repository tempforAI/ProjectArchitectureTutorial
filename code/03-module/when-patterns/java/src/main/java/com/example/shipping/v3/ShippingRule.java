package com.example.shipping.v3;

import com.example.shipping.ShippingOrder;

/**
 * 第三版的核心：一种配送方式 = 一条运费规则。
 *
 * 新增一种配送方式，就是新增一个实现类，再注册到 ShippingFeeCalculator，
 * 已有的规则和计算器本身都不用改。
 */
public interface ShippingRule {

    /** 配送方式的代码，例如 STANDARD */
    String kind();

    /** 计算运费（分）；不支持的情况抛 IllegalArgumentException */
    long fee(ShippingOrder order);
}
