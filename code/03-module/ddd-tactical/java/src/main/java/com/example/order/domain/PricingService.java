package com.example.order.domain;

/**
 * 领域服务（Domain Service）：会员优惠。
 *
 * 为什么不放进 Order？因为这条规则同时需要「订单」和「顾客」两个聚合的信息，
 * 放进任何一个都不自然：放进 Order，订单就得认识顾客等级；放进 Customer，顾客就得认识订单行。
 * 这种「跨聚合、但仍是纯业务规则」的逻辑，就放在领域服务里。
 *
 * 领域服务是无状态的，不碰数据库、不发消息，只做业务计算。
 */
public class PricingService {

    /** 满 199 元才享受会员折扣，金牌 95 折、银牌 98 折 */
    static final Money MEMBER_THRESHOLD = Money.cny(19900);

    public Money memberDiscount(Order order, Customer customer) {
        Money total = order.total();
        if (customer.level() == Customer.Level.NORMAL || MEMBER_THRESHOLD.greaterThan(total)) {
            return Money.zero();
        }
        return total.minus(total.percent(customer.level().pricePercent));
    }
}
