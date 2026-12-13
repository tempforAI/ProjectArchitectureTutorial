import java.util.List;
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collectors;

/**
 * 策略模式（Strategy）：支付方式选择
 *
 * 痛点：支付宝、微信、银行卡、花呗分期……每种支付方式的「手续费怎么算、怎么发起支付」都不一样。
 *       全写在一个 switch 里，每接一个新渠道都要改它。
 * 做法：把「一种支付方式」封装成一个策略类，它们实现同一个接口；收银台按用户的选择挑一个来用。
 *
 * 运行：java StrategyDemo.java
 */
public class StrategyDemo {

    record PayResult(String channel, long amountCents, long feeCents, String detail) {
    }

    /** 策略接口：所有支付方式都长这样 */
    interface PaymentStrategy {
        String channel();                       // 渠道名，用来挑选策略

        PayResult pay(String orderId, long amountCents);
    }

    static class AlipayStrategy implements PaymentStrategy {
        public String channel() {
            return "ALIPAY";
        }

        public PayResult pay(String orderId, long amount) {
            long fee = amount * 6 / 1000;       // 费率 0.6%（商家承担，示意）
            return new PayResult(channel(), amount, fee, "跳转支付宝收银台，订单 " + orderId);
        }
    }

    static class WechatPayStrategy implements PaymentStrategy {
        public String channel() {
            return "WECHAT";
        }

        public PayResult pay(String orderId, long amount) {
            long fee = amount * 6 / 1000;
            return new PayResult(channel(), amount, fee, "拉起微信支付，订单 " + orderId);
        }
    }

    /** 花呗分期：用户要多付分期手续费，计算方式和前两个完全不同 */
    static class InstallmentStrategy implements PaymentStrategy {
        private final int periods;

        InstallmentStrategy(int periods) {
            this.periods = periods;
        }

        public String channel() {
            return "INSTALLMENT_" + periods;
        }

        public PayResult pay(String orderId, long amount) {
            int ratePermille = switch (periods) {   // 分期费率：3 期 2.3%，6 期 4.5%，12 期 7.5%
                case 3 -> 23;
                case 6 -> 45;
                default -> 75;
            };
            long fee = amount * ratePermille / 1000;
            long perPeriod = (amount + fee + periods - 1) / periods;
            return new PayResult(channel(), amount + fee, fee, "分 " + periods + " 期，每期 " + perPeriod + " 分");
        }
    }

    /** 收银台（上下文）：只负责「按渠道名挑一个策略」，不知道任何一种支付的细节 */
    static class Checkout {
        private final Map<String, PaymentStrategy> strategies;

        Checkout(List<PaymentStrategy> all) {
            // 在 Spring 里，这个 List 可以由容器自动注入所有 PaymentStrategy 实现
            this.strategies = all.stream().collect(Collectors.toMap(PaymentStrategy::channel, Function.identity()));
        }

        PayResult pay(String channel, String orderId, long amount) {
            PaymentStrategy s = strategies.get(channel);
            if (s == null) {
                throw new IllegalArgumentException("不支持的支付方式：" + channel);
            }
            return s.pay(orderId, amount);
        }
    }

    static void check(boolean ok, String what) {
        if (!ok) throw new AssertionError("❌ " + what);
        System.out.println("  ✅ " + what);
    }

    public static void main(String[] args) {
        Checkout checkout = new Checkout(List.of(new AlipayStrategy(), new WechatPayStrategy(),
                new InstallmentStrategy(3), new InstallmentStrategy(12)));
        for (String ch : List.of("ALIPAY", "WECHAT", "INSTALLMENT_3", "INSTALLMENT_12")) {
            PayResult r = checkout.pay(ch, "O1001", 99900);
            System.out.printf("  %-15s 实付 %6d 分，手续费 %4d 分 | %s%n", ch, r.amountCents(), r.feeCents(), r.detail());
        }
        check(checkout.pay("INSTALLMENT_12", "O1", 99900).amountCents() == 107392, "12 期分期：999 元 + 7.5% 手续费 = 1073.92 元");
        try {
            checkout.pay("BITCOIN", "O1", 100);
        } catch (IllegalArgumentException e) {
            check(e.getMessage().contains("不支持"), "不认识的渠道直接报错，而不是悄悄走默认分支");
        }
        System.out.println("  新接一个「银联云闪付」？新增一个 PaymentStrategy 实现类，Checkout 不用改。");
    }
}
