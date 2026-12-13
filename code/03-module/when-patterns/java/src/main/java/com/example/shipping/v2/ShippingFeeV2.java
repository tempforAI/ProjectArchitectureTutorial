package com.example.shipping.v2;

import com.example.shipping.ShippingOrder;

import java.util.Set;

/**
 * 第二版：一年后，配送方式从 2 种长到了 8 种，还加了会员规则、偏远地区规则。
 *
 * 这是「真实项目里 if-else 长歪了」的样子，注意这些坏味道：
 *  1. 一个方法 90 多行，每加一种配送方式都要改它；
 *  2. 「按 kg 向上取整」「偏远地区判断」「会员规则」在好几个分支里重复，而且写法还不一样；
 *  3. 冷链的包邮判断用的是 &gt;，其他都是 &gt;=。是故意的还是手误？没人记得了；
 *  4. 想单独测「冷链」，必须构造一个能走进第 5 个分支的订单，并且确认前面 4 个分支都没拦住它。
 *
 * 注意：这个类是重构前的「现状」，特征测试（CharacterizationTest）会把它的行为原样锁住。
 */
public class ShippingFeeV2 {

    private static final Set<String> REMOTE = Set.of("乌鲁木齐", "拉萨", "喀什");

    public long fee(ShippingOrder o) {
        String k = o.kind();
        boolean remote = REMOTE.contains(o.city());
        if (k.equals("STANDARD")) {
            if (o.member()) {
                return 0;                                   // 会员普通快递全免
            }
            int kg = Math.max(1, (o.weightGram() + 999) / 1000);
            long fee = 800 + (kg - 1) * 200L;
            if (remote) {
                return fee + 1500;                          // 偏远地区加 15 元，且不参与满额包邮
            }
            if (o.subtotalCents() >= 9900) {
                return 0;
            }
            return fee;
        } else if (k.equals("SAME_CITY")) {
            if (!o.city().equals("上海")) {
                throw new IllegalArgumentException("同城配送只支持上海");
            }
            return o.subtotalCents() >= 19900 ? 0 : 1200;
        } else if (k.equals("ECONOMY")) {
            if (REMOTE.contains(o.city())) {               // 又写了一遍偏远判断
                throw new IllegalArgumentException("经济快递不送偏远地区");
            }
            if (o.member() || o.subtotalCents() >= 5900) {
                return 0;
            }
            int kg = o.weightGram() / 1000 + (o.weightGram() % 1000 == 0 ? 0 : 1);   // 取整写法和上面不一样
            if (kg < 1) {
                kg = 1;
            }
            return 600 + (kg - 1) * 150L;
        } else if (k.equals("NEXT_DAY")) {
            if (remote) {
                throw new IllegalArgumentException("次日达不支持偏远地区");
            }
            int kg = Math.max(1, (o.weightGram() + 999) / 1000);
            long fee = 1800 + (kg - 1) * 600L;
            if (o.member()) {
                fee = fee / 2;                              // 会员次日达半价
            }
            return fee;
        } else if (k.equals("COLD_CHAIN")) {
            if (remote) {
                throw new IllegalArgumentException("冷链不支持偏远地区");
            }
            if (o.subtotalCents() > 29900) {                // 注意：这里是 >，不是 >=
                return 0;
            }
            int kg = Math.max(1, (o.weightGram() + 999) / 1000);
            return 2500 + kg * 500L;
        } else if (k.equals("BULKY")) {
            if (o.weightGram() < 20000) {
                throw new IllegalArgumentException("大件物流要求 20kg 以上");
            }
            int kg = (o.weightGram() + 999) / 1000;
            long fee = Math.max(5000, kg * 150L);
            if (remote) {
                fee += 5000;
            }
            return fee;
        } else if (k.equals("OVERSEAS")) {
            int units = (o.weightGram() + 499) / 500;      // 海外按 500 克计费
            return 4500 + units * 1000L;
        } else if (k.equals("PICKUP")) {
            return 0;
        } else {
            throw new IllegalArgumentException("不支持的配送方式：" + k);
        }
    }
}
