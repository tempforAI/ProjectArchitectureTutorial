import java.util.ArrayList;
import java.util.List;

/**
 * O：开闭原则（Open/Closed Principle）
 * 对扩展开放，对修改关闭：加新功能时，尽量「加新代码」，而不是「改旧代码」。
 *
 * 场景：下单送积分。运营每个月都会加新的积分活动。
 * 运行：java OcpDemo.java
 */
public class OcpDemo {

    record Order(long amountCents, boolean firstOrder, boolean birthday, String day) {
    }

    // ============ 反例：每加一个活动，都要改这个方法 ============

    static class BadPointsCalculator {
        long points(Order o) {
            long p = o.amountCents() / 100;          // 每消费 1 元得 1 分
            if (o.firstOrder()) {
                p += 100;                            // 新人首单 +100
            }
            if (o.birthday()) {
                p *= 2;                              // 生日双倍
            }
            // 下个月：周五会员日 +50？在这里再加一个 if。
            // 再下个月：大促三倍？再加一个 if。这个方法每个月都被改一次，
            // 每次都要回归测试所有旧活动，一不小心就把生日双倍的顺序搞错。
            return p;
        }
    }

    // ============ 正例：每个活动是一个规则，计算器对修改关闭 ============

    /** 一条积分规则：拿到「目前的积分」，返回「这条规则处理后的积分」 */
    interface PointsRule {
        long apply(Order order, long current);
    }

    static class BaseRule implements PointsRule {
        public long apply(Order o, long current) {
            return current + o.amountCents() / 100;
        }
    }

    static class FirstOrderRule implements PointsRule {
        public long apply(Order o, long current) {
            return o.firstOrder() ? current + 100 : current;
        }
    }

    static class BirthdayRule implements PointsRule {
        public long apply(Order o, long current) {
            return o.birthday() ? current * 2 : current;
        }
    }

    /** 新活动「周五会员日 +50」：只新增这个类，PointsCalculator 一个字不改。 */
    static class FridayRule implements PointsRule {
        public long apply(Order o, long current) {
            return "FRI".equals(o.day()) ? current + 50 : current;
        }
    }

    /** 计算器只负责「按顺序跑一遍规则」。规则列表从外面传进来（在 Spring 里可以自动注入所有 PointsRule）。 */
    static class PointsCalculator {
        private final List<PointsRule> rules;

        PointsCalculator(List<PointsRule> rules) {
            this.rules = List.copyOf(rules);
        }

        long points(Order o) {
            long p = 0;
            for (PointsRule r : rules) {
                p = r.apply(o, p);
            }
            return p;
        }
    }

    static void check(boolean ok, String what) {
        if (!ok) throw new AssertionError("❌ " + what);
        System.out.println("  ✅ " + what);
    }

    public static void main(String[] args) {
        Order o = new Order(25800, true, true, "FRI");
        System.out.println("反例：所有活动写在一个方法里，加活动就要改它");
        System.out.println("  积分 = " + new BadPointsCalculator().points(o) + "（周五活动还没法加，除非改代码）");

        System.out.println();
        System.out.println("正例：活动 = 规则，加活动 = 加一个类");
        List<PointsRule> rules = new ArrayList<>(List.of(new BaseRule(), new FirstOrderRule(), new BirthdayRule()));
        check(new PointsCalculator(rules).points(o) == 716, "258 元 + 首单 100，生日翻倍 = 716 分");
        rules.add(new FridayRule());
        check(new PointsCalculator(rules).points(o) == 766, "新增 FridayRule 后 = 766 分，PointsCalculator 没改一行");
        check(new PointsCalculator(rules).points(new Order(1000, false, false, "MON")) == 10, "普通订单只按金额算");
    }
}
