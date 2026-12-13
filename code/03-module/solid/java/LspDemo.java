import java.util.ArrayList;
import java.util.List;

/**
 * L：里氏替换原则（Liskov Substitution Principle）
 * 子类必须能「无缝替换」父类：凡是用父类的地方，换成子类后程序照样正确，调用方不需要 if 判断。
 *
 * 场景：售后退款。微信、支付宝都能原路退回，可「货到付款」没法线上退。
 * 运行：java LspDemo.java
 */
public class LspDemo {

    // ============ 反例：子类继承了一个它做不到的承诺 ============

    static abstract class Payment {
        final String orderId;
        final long amount;

        Payment(String orderId, long amount) {
            this.orderId = orderId;
            this.amount = amount;
        }

        abstract String pay();

        /** 父类的承诺：调用 refund 就能把钱原路退回 */
        abstract String refund();
    }

    static class WechatPayment extends Payment {
        WechatPayment(String id, long amt) {
            super(id, amt);
        }

        String pay() {
            return "微信已扣款 " + amount;
        }

        String refund() {
            return "微信原路退回 " + amount;
        }
    }

    /** 货到付款：钱在快递员手里，根本没法线上原路退。只好抛异常，违背了父类的承诺。 */
    static class CashOnDeliveryPayment extends Payment {
        CashOnDeliveryPayment(String id, long amt) {
            super(id, amt);
        }

        String pay() {
            return "等待快递员收款 " + amount;
        }

        String refund() {
            throw new UnsupportedOperationException("货到付款不支持线上退款");
        }
    }

    /** 售后服务以为所有 Payment 都能退，结果批量退款到一半就崩了。 */
    static List<String> refundAll(List<Payment> payments) {
        List<String> done = new ArrayList<>();
        for (Payment p : payments) {
            done.add(p.refund());
        }
        return done;
    }

    // ============ 正例：只承诺自己做得到的事 ============

    interface Pay {
        String orderId();

        long amount();

        String pay();
    }

    /** 「能原路退款」是一种额外的能力，单独成为一个接口。只有真能退的才实现它。 */
    interface Refundable extends Pay {
        String refund();
    }

    record Wechat(String orderId, long amount) implements Refundable {
        public String pay() {
            return "微信已扣款 " + amount;
        }

        public String refund() {
            return "微信原路退回 " + amount;
        }
    }

    record Alipay(String orderId, long amount) implements Refundable {
        public String pay() {
            return "支付宝已扣款 " + amount;
        }

        public String refund() {
            return "支付宝原路退回 " + amount;
        }
    }

    record CashOnDelivery(String orderId, long amount) implements Pay {
        public String pay() {
            return "等待快递员收款 " + amount;
        }
    }

    /** 线上退款只接收 Refundable：编译器保证不会有人把货到付款塞进来。 */
    static List<String> refundOnline(List<Refundable> payments) {
        return payments.stream().map(Refundable::refund).toList();
    }

    /** 售后入口：能原路退的走线上，其余转人工（线下退款流程） */
    static List<String> afterSale(List<Pay> payments) {
        List<String> result = new ArrayList<>();
        for (Pay p : payments) {
            if (p instanceof Refundable r) {
                result.add(r.refund());
            } else {
                result.add("订单 " + p.orderId() + " 转人工：联系用户线下退款 " + p.amount());
            }
        }
        return result;
    }

    static void check(boolean ok, String what) {
        if (!ok) throw new AssertionError("❌ " + what);
        System.out.println("  ✅ " + what);
    }

    public static void main(String[] args) {
        System.out.println("反例：CashOnDeliveryPayment 是 Payment 的子类，却做不到 refund");
        try {
            refundAll(List.of(new WechatPayment("O1", 100), new CashOnDeliveryPayment("O2", 200)));
        } catch (UnsupportedOperationException e) {
            System.out.println("  💥 批量退款崩溃：" + e.getMessage() + "（O1 已退，O2 卡住，数据不一致）");
        }

        System.out.println();
        System.out.println("正例：「能退款」单独成为一个接口，只有做得到的才实现它");
        check(refundOnline(List.of(new Wechat("O1", 100), new Alipay("O3", 300))).size() == 2,
                "refundOnline 只接收 Refundable，货到付款根本传不进来（编译期就拦住了）");
        List<String> r = afterSale(List.of(new Wechat("O1", 100), new CashOnDelivery("O2", 200)));
        r.forEach(s -> System.out.println("    " + s));
        check(r.get(1).contains("转人工"), "售后流程不再崩溃，货到付款转线下处理");
    }
}
