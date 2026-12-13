package com.example.shipping;

import java.util.List;

/**
 * 特征测试（Characterization Test）用的样例表。
 *
 * 特征测试不问「应该是多少」，只问「现在是多少」：把重构前代码（v2）的真实输出原样记下来，
 * 重构后的代码（v3）必须对每一个样例给出完全一样的结果，包括报错。
 * 挑样例的诀窍：每个分支至少一个；每个边界（刚好 99 元、刚好 20kg、刚好 1000 克）两边各一个；
 * 每个特殊规则（会员、偏远）都要覆盖到。
 *
 * @param name     样例说明
 * @param order    输入
 * @param expected 期望运费（分）；为 null 时表示期望报错
 * @param error    期望的报错信息
 */
public record Cases(String name, ShippingOrder order, Long expected, String error) {

    static Cases ok(String name, ShippingOrder o, long fee) {
        return new Cases(name, o, fee, null);
    }

    static Cases err(String name, ShippingOrder o, String error) {
        return new Cases(name, o, null, error);
    }

    public static List<Cases> all() {
        return List.of(
                ok("普通 1kg 不满额", ShippingOrder.of("STANDARD", 1000, "杭州", 5000), 800),
                ok("普通 1001 克算 2kg", ShippingOrder.of("STANDARD", 1001, "杭州", 5000), 1000),
                ok("普通 刚好满 99 包邮", ShippingOrder.of("STANDARD", 3000, "杭州", 9900), 0),
                ok("普通 差 1 分不包邮", ShippingOrder.of("STANDARD", 3000, "杭州", 9899), 1200),
                ok("普通 偏远加 15 元不包邮", ShippingOrder.of("STANDARD", 2000, "拉萨", 50000), 2500),
                ok("普通 会员全免（偏远也免）", ShippingOrder.of("STANDARD", 2000, "拉萨", 100).asMember(), 0),
                ok("同城 不满额", ShippingOrder.of("SAME_CITY", 5000, "上海", 10000), 1200),
                ok("同城 满 199", ShippingOrder.of("SAME_CITY", 5000, "上海", 19900), 0),
                err("同城 外地", ShippingOrder.of("SAME_CITY", 500, "北京", 10000), "同城配送只支持上海"),
                ok("经济 2.5kg", ShippingOrder.of("ECONOMY", 2500, "成都", 3000), 900),
                ok("经济 0 克按 1kg", ShippingOrder.of("ECONOMY", 0, "成都", 3000), 600),
                ok("经济 会员免", ShippingOrder.of("ECONOMY", 2500, "成都", 3000).asMember(), 0),
                err("经济 偏远", ShippingOrder.of("ECONOMY", 1000, "喀什", 3000), "经济快递不送偏远地区"),
                ok("次日达 3kg", ShippingOrder.of("NEXT_DAY", 3000, "北京", 99999), 3000),
                ok("次日达 会员半价", ShippingOrder.of("NEXT_DAY", 3000, "北京", 0).asMember(), 1500),
                err("次日达 偏远", ShippingOrder.of("NEXT_DAY", 1000, "乌鲁木齐", 0), "次日达不支持偏远地区"),
                ok("冷链 2kg", ShippingOrder.of("COLD_CHAIN", 2000, "南京", 10000), 3500),
                ok("冷链 刚好 299 仍收费（v2 用的是 >）", ShippingOrder.of("COLD_CHAIN", 2000, "南京", 29900), 3500),
                ok("冷链 299.01 包邮", ShippingOrder.of("COLD_CHAIN", 2000, "南京", 29901), 0),
                ok("大件 25kg 按最低 50 元", ShippingOrder.of("BULKY", 25000, "广州", 0), 5000),
                ok("大件 40kg", ShippingOrder.of("BULKY", 40000, "广州", 0), 6000),
                ok("大件 偏远加 50 元", ShippingOrder.of("BULKY", 40000, "拉萨", 0), 11000),
                err("大件 不足 20kg", ShippingOrder.of("BULKY", 19999, "广州", 0), "大件物流要求 20kg 以上"),
                ok("海外 1.2kg 按 3 个 500 克", ShippingOrder.of("OVERSEAS", 1200, "东京", 0), 7500),
                ok("海外 会员没有折扣", ShippingOrder.of("OVERSEAS", 500, "东京", 0).asMember(), 5500),
                ok("自提", ShippingOrder.of("PICKUP", 9000, "上海", 0), 0),
                err("不认识的配送方式", ShippingOrder.of("DRONE", 100, "上海", 0), "不支持的配送方式：DRONE"));
    }
}
