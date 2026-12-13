import java.math.BigDecimal;
import java.math.RoundingMode;

/**
 * D：依赖倒置原则（Dependency Inversion Principle）
 * 高层的业务代码不应该依赖低层的技术细节，两者都应该依赖「抽象」（接口）。
 * 而且这个接口应该由高层（业务）来定义，说业务的语言。
 *
 * 场景：跨境商品要按汇率把美元价换算成人民币价。
 * 运行：java DipDemo.java
 */
public class DipDemo {

    // ============ 反例：业务直接依赖某家银行的 SDK ============

    /** 某银行的汇率 SDK（低层细节）。真实环境要联网、要密钥，偶尔还会超时。 */
    static class BankRateSdk {
        static int calls = 0;

        String queryRate(String pair, String apiKey) {
            calls++;
            System.out.println("    🌐 [联网] 请求银行汇率接口 " + pair + "（真实调用，可能超时）");
            return "7.1234";   // 银行返回的是字符串
        }
    }

    static class BadPriceService {
        // 业务类里直接 new 低层的 SDK，还知道它的参数格式、密钥、返回类型
        private final BankRateSdk sdk = new BankRateSdk();

        long cnyPriceCents(long usdCents) {
            BigDecimal rate = new BigDecimal(sdk.queryRate("USD/CNY", "SECRET-KEY"));
            return BigDecimal.valueOf(usdCents).multiply(rate).setScale(0, RoundingMode.HALF_UP).longValue();
        }
    }

    // ============ 正例：业务定义接口，技术细节去实现它 ============

    /** 由「价格业务」定义的接口，说的是业务语言：我要某两种货币之间的汇率。 */
    interface ExchangeRateProvider {
        BigDecimal rate(String from, String to);
    }

    /** 高层业务：只依赖接口，完全不知道汇率从哪来 */
    static class CrossBorderPriceService {
        private final ExchangeRateProvider rates;

        CrossBorderPriceService(ExchangeRateProvider rates) {
            this.rates = rates;
        }

        long cnyPriceCents(long usdCents) {
            return BigDecimal.valueOf(usdCents).multiply(rates.rate("USD", "CNY"))
                    .setScale(0, RoundingMode.HALF_UP).longValue();
        }
    }

    /** 低层细节一：对接银行 SDK（适配成业务需要的样子） */
    static class BankRateProvider implements ExchangeRateProvider {
        private final BankRateSdk sdk = new BankRateSdk();

        public BigDecimal rate(String from, String to) {
            return new BigDecimal(sdk.queryRate(from + "/" + to, "SECRET-KEY"));
        }
    }

    /** 低层细节二：固定汇率（测试用，或者银行接口挂了时的兜底） */
    record FixedRateProvider(BigDecimal value) implements ExchangeRateProvider {
        public BigDecimal rate(String from, String to) {
            return value;
        }
    }

    static void check(boolean ok, String what) {
        if (!ok) throw new AssertionError("❌ " + what);
        System.out.println("  ✅ " + what);
    }

    public static void main(String[] args) {
        System.out.println("反例：想测一下换算逻辑，却必须真的联网调用银行");
        long bad = new BadPriceService().cnyPriceCents(1999);
        System.out.println("  19.99 美元 = " + bad + " 分人民币，联网次数 " + BankRateSdk.calls);

        System.out.println();
        System.out.println("正例：测试时注入固定汇率，不联网、结果可预期");
        BankRateSdk.calls = 0;
        CrossBorderPriceService test = new CrossBorderPriceService(new FixedRateProvider(new BigDecimal("7.00")));
        check(test.cnyPriceCents(1999) == 13993, "19.99 美元 × 7.00 = 139.93 元");
        check(BankRateSdk.calls == 0, "测试过程没有联网");
        CrossBorderPriceService prod = new CrossBorderPriceService(new BankRateProvider());
        check(prod.cnyPriceCents(1999) == 14240, "生产环境注入银行实现：19.99 × 7.1234 ≈ 142.40 元");
        System.out.println("  换一家银行？新写一个 ExchangeRateProvider 实现，CrossBorderPriceService 不用改。");
    }
}
