package com.example.shipping.v3;

import java.util.Set;

/**
 * v2 里重复了好几遍的小逻辑，重构时先把它们收拢到这里（这一步叫「提取函数」）。
 * 收拢之后，「按 kg 向上取整」只有一种写法，偏远地区名单也只有一份。
 */
final class Weights {

    static final Set<String> REMOTE = Set.of("乌鲁木齐", "拉萨", "喀什");

    private Weights() {
    }

    /** 按 kg 向上取整，最少 1kg */
    static int kg(int gram) {
        return Math.max(1, (gram + 999) / 1000);
    }

    /** 首重 + 续重 */
    static long firstAndExtra(int gram, long first, long extraPerKg) {
        return first + (kg(gram) - 1) * extraPerKg;
    }

    static boolean remote(String city) {
        return REMOTE.contains(city);
    }

    static void rejectRemote(String city, String message) {
        if (remote(city)) {
            throw new IllegalArgumentException(message);
        }
    }
}
