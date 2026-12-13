import java.util.ArrayList;
import java.util.List;

/**
 * I：接口隔离原则（Interface Segregation Principle）
 * 不要强迫一个类去实现它用不上的方法。接口要小而专，而不是大而全。
 *
 * 场景：接入多家物流公司。顺丰什么都能做，同城跑腿只能送、不能报关、也没有冷链。
 * 运行：java IspDemo.java
 */
public class IspDemo {

    // ============ 反例：一个「胖接口」 ============

    interface FatLogistics {
        String createWaybill(String orderId);      // 下运单

        String track(String waybill);              // 查轨迹

        String declareCustoms(String orderId);     // 跨境报关

        double coldChainTemperature(String waybill); // 冷链温度
    }

    /** 同城跑腿用不上报关和冷链，却被逼着实现，只能抛异常或者返回假数据。 */
    static class BadCityCourier implements FatLogistics {
        public String createWaybill(String orderId) {
            return "CITY-" + orderId;
        }

        public String track(String waybill) {
            return "骑手距您 1.2 公里";
        }

        public String declareCustoms(String orderId) {
            throw new UnsupportedOperationException("同城跑腿不能报关");
        }

        public double coldChainTemperature(String waybill) {
            return 0;   // 返回一个假值，调用方会误以为「温度 0 度，正常」
        }
    }

    // ============ 正例：按能力拆成几个小接口 ============

    interface Shipping {
        String createWaybill(String orderId);

        String track(String waybill);
    }

    interface CustomsCapable {
        String declareCustoms(String orderId);
    }

    interface ColdChainCapable {
        double coldChainTemperature(String waybill);
    }

    /** 同城跑腿：只实现它做得到的 */
    static class CityCourier implements Shipping {
        public String createWaybill(String orderId) {
            return "CITY-" + orderId;
        }

        public String track(String waybill) {
            return "骑手距您 1.2 公里";
        }
    }

    /** 顺丰（示意）：能力全，就多实现几个接口 */
    static class SfExpress implements Shipping, CustomsCapable, ColdChainCapable {
        public String createWaybill(String orderId) {
            return "SF-" + orderId;
        }

        public String track(String waybill) {
            return "已到达【上海转运中心】";
        }

        public String declareCustoms(String orderId) {
            return "报关单已提交：" + orderId;
        }

        public double coldChainTemperature(String waybill) {
            return 3.5;
        }
    }

    /** 生鲜发货服务只依赖它需要的能力：既要能发货，又要有冷链 */
    static <T extends Shipping & ColdChainCapable> String shipFreshFood(T carrier, String orderId) {
        String wb = carrier.createWaybill(orderId);
        return wb + " 当前温度 " + carrier.coldChainTemperature(wb) + "℃";
    }

    static void check(boolean ok, String what) {
        if (!ok) throw new AssertionError("❌ " + what);
        System.out.println("  ✅ " + what);
    }

    public static void main(String[] args) {
        System.out.println("反例：同城跑腿被迫实现报关和冷链");
        FatLogistics bad = new BadCityCourier();
        System.out.println("  冷链温度 = " + bad.coldChainTemperature("CITY-1") + "℃（假数据！冰淇淋可能已经化了）");
        try {
            bad.declareCustoms("O1");
        } catch (UnsupportedOperationException e) {
            System.out.println("  💥 " + e.getMessage());
        }

        System.out.println();
        System.out.println("正例：小接口，按需实现");
        List<Shipping> all = new ArrayList<>(List.of(new CityCourier(), new SfExpress()));
        check(all.stream().allMatch(c -> c.createWaybill("O1") != null), "所有物流都能下运单、查轨迹");
        check(shipFreshFood(new SfExpress(), "O9").contains("3.5"), "生鲜发货只接受「有冷链」的承运商");
        check(!(new CityCourier() instanceof ColdChainCapable), "同城跑腿没有冷链能力，编译器不允许把它传给 shipFreshFood");
    }
}
