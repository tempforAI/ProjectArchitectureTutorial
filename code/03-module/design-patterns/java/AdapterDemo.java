import java.util.HashMap;
import java.util.List;
import java.util.Map;

/**
 * 适配器模式（Adapter）：接入第三方物流
 *
 * 痛点：我们的发货代码希望用统一的方式下运单：「给我一个包裹信息，还我一个运单号」。
 *       可是顺丰 SDK 要一个 Map、重量用千克、返回一个嵌套的结果；
 *       京东物流 SDK 要它自己的 JdWaybill 对象、重量用克、失败时返回错误码而不是抛异常。
 *       如果业务代码直接调用这些 SDK，到处都是「顺丰怎样、京东怎样」的判断。
 * 做法：定义我们自己的接口，给每家 SDK 写一个「转接头」，把对方的接口翻译成我们的接口。
 *
 * 运行：java AdapterDemo.java
 */
public class AdapterDemo {

    // ============ 我们自己的接口（业务只认这个） ============

    record Parcel(String orderId, String toCity, int weightGram) {
    }

    interface ShippingProvider {
        String name();

        /** 下运单，返回运单号；失败抛 ShippingException */
        String createShipment(Parcel p);
    }

    static class ShippingException extends RuntimeException {
        ShippingException(String msg) {
            super(msg);
        }
    }

    // ============ 第三方 SDK（我们改不了的代码，接口五花八门） ============

    /** 模拟顺丰开放平台 SDK：参数是 Map，重量单位千克，返回嵌套 Map */
    static class SfOpenApiSdk {
        Map<String, Object> placeOrder(Map<String, Object> req) {
            double kg = (double) req.get("cargo_weight_kg");
            return Map.of("success", true, "data", Map.of("waybillNo", "SF" + (long) (kg * 1000) + req.get("orderid")));
        }
    }

    /** 模拟京东物流 SDK：参数是自己的对象，重量单位克，失败返回错误码 */
    static class JdLogisticsSdk {
        static class JdWaybill {
            String bizOrderNo;
            String receiverCity;
            int grossWeight;   // 克
        }

        record JdResponse(int code, String deliveryId, String msg) {
        }

        JdResponse submit(JdWaybill w) {
            if (w.receiverCity.equals("拉萨")) {
                return new JdResponse(4001, null, "超出配送范围");
            }
            return new JdResponse(0, "JD" + w.bizOrderNo, "ok");
        }
    }

    // ============ 适配器：把对方的接口翻译成我们的接口 ============

    static class SfAdapter implements ShippingProvider {
        private final SfOpenApiSdk sdk = new SfOpenApiSdk();

        public String name() {
            return "顺丰";
        }

        @SuppressWarnings("unchecked")
        public String createShipment(Parcel p) {
            Map<String, Object> req = new HashMap<>();
            req.put("orderid", p.orderId());
            req.put("d_city", p.toCity());
            req.put("cargo_weight_kg", p.weightGram() / 1000.0);          // 克 → 千克
            Map<String, Object> resp = sdk.placeOrder(req);
            if (!(Boolean) resp.get("success")) {
                throw new ShippingException("顺丰下单失败");
            }
            return (String) ((Map<String, Object>) resp.get("data")).get("waybillNo");
        }
    }

    static class JdAdapter implements ShippingProvider {
        private final JdLogisticsSdk sdk = new JdLogisticsSdk();

        public String name() {
            return "京东物流";
        }

        public String createShipment(Parcel p) {
            JdLogisticsSdk.JdWaybill w = new JdLogisticsSdk.JdWaybill();
            w.bizOrderNo = p.orderId();
            w.receiverCity = p.toCity();
            w.grossWeight = p.weightGram();
            JdLogisticsSdk.JdResponse r = sdk.submit(w);
            if (r.code() != 0) {                                          // 错误码 → 我们统一的异常
                throw new ShippingException("京东物流下单失败：" + r.msg());
            }
            return r.deliveryId();
        }
    }

    // ============ 业务代码：只认 ShippingProvider ============

    static String ship(ShippingProvider provider, Parcel p) {
        try {
            String no = provider.createShipment(p);
            return provider.name() + " 运单号 " + no;
        } catch (ShippingException e) {
            return provider.name() + " 失败：" + e.getMessage() + "，换下一家";
        }
    }

    static void check(boolean ok, String what) {
        if (!ok) throw new AssertionError("❌ " + what);
        System.out.println("  ✅ " + what);
    }

    public static void main(String[] args) {
        Parcel p = new Parcel("O88", "杭州", 1500);
        for (ShippingProvider sp : List.of(new SfAdapter(), new JdAdapter())) {
            System.out.println("  " + ship(sp, p));
        }
        check(new SfAdapter().createShipment(p).equals("SF1500O88"), "顺丰适配器把 1500 克换算成 1.5 千克，再把嵌套结果取出来");
        check(ship(new JdAdapter(), new Parcel("O89", "拉萨", 500)).contains("超出配送范围"), "京东的错误码被翻译成统一的异常");
        System.out.println("  接入第三家「中通」？写一个 ZtoAdapter，发货业务代码一行不改。");
    }
}
