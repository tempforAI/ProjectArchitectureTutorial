package com.example.shipping;

import com.example.shipping.v1.ShippingFeeV1;
import com.example.shipping.v2.ShippingFeeV2;
import com.example.shipping.v3.ShippingFeeCalculator;
import com.example.shipping.v3.ShippingRule;

import java.util.function.ToLongFunction;

/** 运行：mvn -q compile exec:java */
public class Demo {

    static String run(ToLongFunction<ShippingOrder> calc, ShippingOrder o) {
        try {
            return String.valueOf(calc.applyAsLong(o));
        } catch (IllegalArgumentException e) {
            return "报错：" + e.getMessage();
        }
    }

    public static void main(String[] args) {
        System.out.println("== v1：两种配送方式，if-else 最清楚");
        ShippingFeeV1 v1 = new ShippingFeeV1();
        System.out.println("  普通快递 1.5kg 50 元 → " + v1.fee(ShippingOrder.of("STANDARD", 1500, "杭州", 5000)) + " 分");
        System.out.println("  同城配送 上海 50 元   → " + v1.fee(ShippingOrder.of("SAME_CITY", 1500, "上海", 5000)) + " 分");

        System.out.println("\n== 特征测试：v2（一大坨 if-else）和 v3（策略）对每个样例的结果必须一模一样");
        ShippingFeeV2 v2 = new ShippingFeeV2();
        ShippingFeeCalculator v3 = ShippingFeeCalculator.defaults();
        int same = 0;
        for (Cases c : Cases.all()) {
            String a = run(v2::fee, c.order());
            String b = run(v3::fee, c.order());
            boolean ok = a.equals(b);
            same += ok ? 1 : 0;
            // 结果一致时只打印一份；不一致时把两边都打出来
            System.out.println(ok ? "  ✅ " + c.name() + " → " + a
                                  : "  ❌ " + c.name() + " → v2=" + a + "，v3=" + b);
        }
        System.out.printf("  一致 %d / %d%n", same, Cases.all().size());

        System.out.println("\n== 重构之后加新需求：「夜间配送」每单 20 元，只需新增一条规则");
        v3.register(new ShippingRule() {
            public String kind() {
                return "NIGHT";
            }

            public long fee(ShippingOrder o) {
                return 2000;
            }
        });
        System.out.println("  夜间配送 → " + v3.fee(ShippingOrder.of("NIGHT", 1000, "上海", 0)) + " 分");
        System.out.println("  现在支持：" + v3.kinds());
    }
}
