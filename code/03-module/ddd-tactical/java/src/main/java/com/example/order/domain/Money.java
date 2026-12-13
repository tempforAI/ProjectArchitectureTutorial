package com.example.order.domain;

import java.util.Objects;

/**
 * 值对象（Value Object）：金额。
 *
 * 值对象的三个特征：
 *  1. 没有身份：两张 100 元的钞票没有区别，只看「值」是否相等（record 自动按值比较）；
 *  2. 不可变：所有运算都返回新对象，不会改掉原来的金额；
 *  3. 自己保证自己合法：负数、币种不一致在构造时就拒绝，用到它的地方不用再检查。
 *
 * 用 long 存「分」，避免 double 的精度问题（0.1 + 0.2 != 0.3）。
 */
public record Money(long cents, String currency) {

    public Money {
        Objects.requireNonNull(currency, "币种不能为空");
        if (cents < 0) {
            throw new DomainException("金额不能为负数：" + cents);
        }
    }

    public static Money cny(long cents) {
        return new Money(cents, "CNY");
    }

    public static Money zero() {
        return cny(0);
    }

    public Money plus(Money other) {
        sameCurrency(other);
        return new Money(cents + other.cents, currency);
    }

    public Money minus(Money other) {
        sameCurrency(other);
        return new Money(cents - other.cents, currency);   // 结果为负会在构造时被拒绝
    }

    public Money times(int quantity) {
        return new Money(cents * quantity, currency);
    }

    /** 按百分比打折，四舍五入到分。例如 percent = 95 表示 95 折 */
    public Money percent(int percent) {
        return new Money(Math.round(cents * percent / 100.0), currency);
    }

    public boolean greaterThan(Money other) {
        sameCurrency(other);
        return cents > other.cents;
    }

    private void sameCurrency(Money other) {
        if (!currency.equals(other.currency)) {
            throw new DomainException("币种不一致：" + currency + " 和 " + other.currency);
        }
    }

    @Override
    public String toString() {
        return String.format("%s %d.%02d", currency, cents / 100, cents % 100);
    }
}
