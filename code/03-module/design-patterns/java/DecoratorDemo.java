/**
 * 装饰器模式（Decorator）：优惠计算叠加
 *
 * 痛点：一笔订单可能同时享受「满 300 减 40」「会员 95 折」「10 元优惠券」，
 *       不同活动有不同的组合方式，顺序还会影响结果。
 *       如果为每种组合写一个类（满减+会员、满减+券、会员+券、三者都有……），类的数量会爆炸。
 * 做法：每种优惠是一层「包装」，包住里面的计算器，在它的结果上再加工一次。想叠几层就包几层。
 *
 * 运行：java DecoratorDemo.java
 */
public class DecoratorDemo {

    /** 所有「价格计算器」的共同接口，装饰器和被装饰者都实现它 */
    interface PriceCalculator {
        long price();             // 单位：分

        String describe();
    }

    /** 最里面的一层：商品原价 */
    record BasePrice(long cents) implements PriceCalculator {
        public long price() {
            return cents;
        }

        public String describe() {
            return "原价 " + cents;
        }
    }

    /** 装饰器的父类：持有一个被包装的计算器 */
    static abstract class Discount implements PriceCalculator {
        protected final PriceCalculator inner;

        Discount(PriceCalculator inner) {
            this.inner = inner;
        }
    }

    static class FullReduction extends Discount {
        private final long threshold, minus;

        FullReduction(PriceCalculator inner, long threshold, long minus) {
            super(inner);
            this.threshold = threshold;
            this.minus = minus;
        }

        public long price() {
            long p = inner.price();
            return p >= threshold ? p - minus : p;
        }

        public String describe() {
            return inner.describe() + " → 满" + threshold / 100 + "减" + minus / 100;
        }
    }

    static class MemberDiscount extends Discount {
        private final int percent;

        MemberDiscount(PriceCalculator inner, int percent) {
            super(inner);
            this.percent = percent;
        }

        public long price() {
            return inner.price() * percent / 100;
        }

        public String describe() {
            return inner.describe() + " → 会员" + percent + "折";
        }
    }

    static class Coupon extends Discount {
        private final long value;

        Coupon(PriceCalculator inner, long value) {
            super(inner);
            this.value = value;
        }

        public long price() {
            return Math.max(0, inner.price() - value);   // 券不能把价格减成负数
        }

        public String describe() {
            return inner.describe() + " → 券" + value / 100 + "元";
        }
    }

    static void check(boolean ok, String what) {
        if (!ok) throw new AssertionError("❌ " + what);
        System.out.println("  ✅ " + what);
    }

    static long show(PriceCalculator p) {
        System.out.printf("  %-44s = %d 分%n", p.describe(), p.price());
        return p.price();
    }

    public static void main(String[] args) {
        PriceCalculator base = new BasePrice(32000);   // 320 元

        long a = show(new Coupon(new MemberDiscount(new FullReduction(base, 30000, 4000), 95), 1000));
        long b = show(new FullReduction(new MemberDiscount(new Coupon(base, 1000), 95), 30000, 4000));
        long c = show(new MemberDiscount(base, 95));
        check(a == 25600, "先满减、再会员折、最后用券：320 → 280 → 266 → 256 元");
        check(b == 29450, "换个顺序结果完全不同：320 → 310 → 294.5，不满 300 了，满减直接失效（所以顺序必须由业务规则定死）");
        check(c == 30400, "只有会员折扣：只包一层");
        System.out.println("  三种优惠、任意组合，只需要 3 个装饰器类，而不是 7 个组合类。");
    }
}
