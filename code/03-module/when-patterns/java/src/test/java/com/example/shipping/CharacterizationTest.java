package com.example.shipping;

import com.example.shipping.v1.ShippingFeeV1;
import com.example.shipping.v2.ShippingFeeV2;
import com.example.shipping.v3.ShippingFeeCalculator;
import org.junit.jupiter.api.DynamicTest;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestFactory;

import java.util.function.ToLongFunction;
import java.util.stream.Stream;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

/**
 * 同一张样例表，分别跑在 v2 和 v3 上。
 * 重构的每一小步都跑一次：全绿才能继续下一步，红了就撤回上一步。
 */
class CharacterizationTest {

    static Stream<DynamicTest> check(String version, ToLongFunction<ShippingOrder> calc) {
        return Cases.all().stream().map(c -> DynamicTest.dynamicTest(version + "：" + c.name(), () -> {
            if (c.expected() == null) {
                IllegalArgumentException e = assertThrows(IllegalArgumentException.class, () -> calc.applyAsLong(c.order()));
                assertEquals(c.error(), e.getMessage());
            } else {
                assertEquals(c.expected(), calc.applyAsLong(c.order()));
            }
        }));
    }

    @TestFactory
    Stream<DynamicTest> v2_重构前的行为被锁住() {
        return check("v2", new ShippingFeeV2()::fee);
    }

    @TestFactory
    Stream<DynamicTest> v3_重构后行为完全一致() {
        return check("v3", ShippingFeeCalculator.defaults()::fee);
    }

    @Test
    void v1_两种配送方式() {
        ShippingFeeV1 v1 = new ShippingFeeV1();
        assertEquals(1000, v1.fee(ShippingOrder.of("STANDARD", 1500, "杭州", 5000)));
        assertEquals(0, v1.fee(ShippingOrder.of("STANDARD", 1500, "杭州", 9900)));
        assertEquals(1200, v1.fee(ShippingOrder.of("SAME_CITY", 1500, "上海", 5000)));
    }

    @Test
    void v3_同一种配送方式不能注册两次() {
        ShippingFeeCalculator calc = ShippingFeeCalculator.defaults();
        assertThrows(IllegalStateException.class, () -> calc.register(new com.example.shipping.v3.ShippingRule() {
            public String kind() {
                return "PICKUP";
            }

            public long fee(ShippingOrder o) {
                return 1;
            }
        }));
    }
}
