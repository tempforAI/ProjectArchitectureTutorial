package com.example.shipping;

/**
 * 计算运费需要的全部输入。三个版本（v1、v2、v3）共用同一个输入，方便对比和做特征测试。
 *
 * @param kind          配送方式，例如 STANDARD、SAME_CITY
 * @param weightGram    包裹重量（克）
 * @param city          收货城市
 * @param subtotalCents 商品金额（分），用来判断是否满额包邮
 * @param member        是否会员
 */
public record ShippingOrder(String kind, int weightGram, String city, long subtotalCents, boolean member) {

    public static ShippingOrder of(String kind, int weightGram, String city, long subtotalCents) {
        return new ShippingOrder(kind, weightGram, city, subtotalCents, false);
    }

    public ShippingOrder asMember() {
        return new ShippingOrder(kind, weightGram, city, subtotalCents, true);
    }
}
