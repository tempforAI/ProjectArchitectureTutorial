package com.example.shipping.v3;

import com.example.shipping.ShippingOrder;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

/**
 * 第三版：计算器只负责「按配送方式找到规则」，不知道任何一种配送方式的细节。
 *
 * 在 Spring 项目里，规则类加上 @Component，构造方法收一个 List&lt;ShippingRule&gt;，
 * 容器会把所有规则自动注入进来，连 defaults() 都不用写。
 */
public class ShippingFeeCalculator {

    private final Map<String, ShippingRule> rules = new LinkedHashMap<>();

    public ShippingFeeCalculator(List<ShippingRule> rules) {
        rules.forEach(this::register);
    }

    public static ShippingFeeCalculator defaults() {
        return new ShippingFeeCalculator(List.of(new StandardRule(), new SameCityRule(), new EconomyRule(),
                new NextDayRule(), new ColdChainRule(), new BulkyRule(), new OverseasRule(), new PickupRule()));
    }

    public ShippingFeeCalculator register(ShippingRule rule) {
        if (rules.putIfAbsent(rule.kind(), rule) != null) {
            throw new IllegalStateException("配送方式重复注册：" + rule.kind());   // 防止两条规则抢同一个名字
        }
        return this;
    }

    public long fee(ShippingOrder o) {
        ShippingRule rule = rules.get(o.kind());
        if (rule == null) {
            throw new IllegalArgumentException("不支持的配送方式：" + o.kind());
        }
        return rule.fee(o);
    }

    public Set<String> kinds() {
        return rules.keySet();
    }
}
