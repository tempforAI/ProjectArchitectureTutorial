package com.example.shipping.v1;

import com.example.shipping.ShippingOrder;

/**
 * 第一版：只有两种配送方式。
 *
 * 这时候 if-else 就是最好的写法：
 *  - 所有规则在一屏之内，读一遍就懂；
 *  - 没有接口、没有注册表，新人不用跳文件；
 *  - 两个分支各只有几行，拆成两个类反而更难读。
 */
public class ShippingFeeV1 {

    public long fee(ShippingOrder o) {
        if (o.kind().equals("STANDARD")) {
            // 普通快递：满 99 包邮，否则首重 1kg 8 元，续重每 kg 2 元
            if (o.subtotalCents() >= 9900) {
                return 0;
            }
            int kg = Math.max(1, (o.weightGram() + 999) / 1000);
            return 800 + (kg - 1) * 200L;
        } else if (o.kind().equals("SAME_CITY")) {
            // 同城配送：只送仓库所在的上海，满 199 包邮，否则一口价 12 元
            if (!o.city().equals("上海")) {
                throw new IllegalArgumentException("同城配送只支持上海");
            }
            return o.subtotalCents() >= 19900 ? 0 : 1200;
        }
        throw new IllegalArgumentException("不支持的配送方式：" + o.kind());
    }
}
