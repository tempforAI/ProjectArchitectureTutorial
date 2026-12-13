import java.util.HashMap;
import java.util.Map;
import java.util.function.Function;

/**
 * 工厂模式（Factory）：创建不同渠道的支付客户端
 *
 * 痛点：支付宝客户端要 appId + 私钥 + 网关地址；微信要 商户号 + API 密钥 + 证书；沙箱和生产地址还不一样。
 *       如果每个用到客户端的地方都自己 new，创建细节就散落在几十个地方，换一次证书改几十处。
 * 做法：把「怎么创建」集中到一个工厂里。调用方只说「我要哪个渠道的客户端」，工厂负责拼装。
 *
 * 和策略模式的区别：工厂管「怎么造出来」，策略管「造出来以后怎么干活」。两者经常一起用。
 * 运行：java FactoryDemo.java
 */
public class FactoryDemo {

    /** 所有支付客户端的共同接口 */
    interface PaymentClient {
        String createPayment(String orderId, long amountCents);
    }

    record PayConfig(String env, Map<String, String> props) {
        String get(String key) {
            String v = props.get(key);
            if (v == null) {
                throw new IllegalStateException("缺少配置项：" + key);
            }
            return v;
        }
    }

    static class AlipayClient implements PaymentClient {
        final String gateway;
        final String appId;

        AlipayClient(String gateway, String appId, String privateKey) {
            this.gateway = gateway;
            this.appId = appId;
        }

        public String createPayment(String orderId, long amount) {
            return "[支付宝 " + gateway + " app=" + appId + "] 订单 " + orderId + " 金额 " + amount;
        }
    }

    static class WechatPayClient implements PaymentClient {
        final String mchId;

        WechatPayClient(String mchId, String apiKey, String certPath, int timeoutMs) {
            this.mchId = mchId;
        }

        public String createPayment(String orderId, long amount) {
            return "[微信支付 商户号=" + mchId + "] 订单 " + orderId + " 金额 " + amount;
        }
    }

    /**
     * 工厂：一个渠道名对应一个「创建函数」。
     * 用注册表（Map）而不是 switch，新渠道只需 register 一行，工厂本身不用改。
     */
    static class PaymentClientFactory {
        private final Map<String, Function<PayConfig, PaymentClient>> creators = new HashMap<>();

        PaymentClientFactory() {
            register("ALIPAY", cfg -> new AlipayClient(
                    "prod".equals(cfg.env()) ? "https://openapi.alipay.com" : "https://openapi-sandbox.dl.alipaydev.com",
                    cfg.get("alipay.appId"), cfg.get("alipay.privateKey")));
            register("WECHAT", cfg -> new WechatPayClient(
                    cfg.get("wechat.mchId"), cfg.get("wechat.apiKey"), cfg.get("wechat.certPath"),
                    "prod".equals(cfg.env()) ? 3000 : 10000));
        }

        void register(String channel, Function<PayConfig, PaymentClient> creator) {
            creators.put(channel, creator);
        }

        PaymentClient create(String channel, PayConfig cfg) {
            Function<PayConfig, PaymentClient> c = creators.get(channel);
            if (c == null) {
                throw new IllegalArgumentException("没有这个渠道的客户端：" + channel);
            }
            return c.apply(cfg);
        }
    }

    static void check(boolean ok, String what) {
        if (!ok) throw new AssertionError("❌ " + what);
        System.out.println("  ✅ " + what);
    }

    public static void main(String[] args) {
        Map<String, String> props = Map.of("alipay.appId", "2021000001", "alipay.privateKey", "***",
                "wechat.mchId", "1900000109", "wechat.apiKey", "***", "wechat.certPath", "/certs/apiclient.p12");
        PaymentClientFactory factory = new PaymentClientFactory();

        PaymentClient sandbox = factory.create("ALIPAY", new PayConfig("dev", props));
        PaymentClient prod = factory.create("ALIPAY", new PayConfig("prod", props));
        System.out.println("  " + sandbox.createPayment("O1", 9900));
        System.out.println("  " + prod.createPayment("O1", 9900));
        check(sandbox.createPayment("O1", 1).contains("sandbox"), "同一个渠道，开发环境自动用沙箱网关");
        check(factory.create("WECHAT", new PayConfig("prod", props)) instanceof WechatPayClient, "按渠道名拿到微信客户端");

        // 新渠道：只注册一个创建函数
        factory.register("UNIONPAY", cfg -> (orderId, amount) -> "[银联云闪付] 订单 " + orderId);
        check(factory.create("UNIONPAY", new PayConfig("prod", props)).createPayment("O2", 1).contains("银联"),
                "新增银联：register 一行，工厂代码不改");
        try {
            factory.create("WECHAT", new PayConfig("prod", Map.of()));
        } catch (IllegalStateException e) {
            check(e.getMessage().contains("wechat.mchId"), "配置缺失在创建时就报错，而不是等到第一笔支付才发现");
        }
    }
}
