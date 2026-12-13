import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Set;

/**
 * 责任链（Chain of Responsibility）：下单校验链
 *
 * 痛点：下单前要过好几道检查：参数是否合法 → 是否黑名单用户 → 库存够不够 → 是否超过限购 → 风控评分。
 *       全写在一个方法里，几十个 if-return；想调整顺序、想给某个活动临时加一道检查，都要改这个大方法。
 * 做法：每道检查是一个「处理者」，排成一条链。每个处理者决定：放行给下一个，还是直接拒绝。
 *
 * 运行：java ChainDemo.java
 */
public class ChainDemo {

    record OrderRequest(String userId, String sku, int quantity, String ip) {
    }

    record CheckResult(boolean passed, String reason) {
        static CheckResult ok() {
            return new CheckResult(true, "通过");
        }

        static CheckResult reject(String why) {
            return new CheckResult(false, why);
        }
    }

    /** 一道检查。next 是链上的下一个处理者。 */
    static abstract class Handler {
        private Handler next;

        Handler then(Handler next) {        // 方便链式组装：a.then(b).then(c)
            this.next = next;
            return next;
        }

        final CheckResult handle(OrderRequest req, List<String> trace) {
            trace.add(name());
            CheckResult r = check(req);
            if (!r.passed() || next == null) {
                return r;                   // 被拒绝，或者已经是最后一个：到此为止
            }
            return next.handle(req, trace);
        }

        abstract String name();

        abstract CheckResult check(OrderRequest req);
    }

    static class ParamCheck extends Handler {
        String name() { return "参数"; }

        CheckResult check(OrderRequest r) {
            return r.quantity() <= 0 ? CheckResult.reject("购买数量必须大于 0") : CheckResult.ok();
        }
    }

    static class BlacklistCheck extends Handler {
        private final Set<String> blacklist;

        BlacklistCheck(Set<String> blacklist) { this.blacklist = blacklist; }

        String name() { return "黑名单"; }

        CheckResult check(OrderRequest r) {
            return blacklist.contains(r.userId()) ? CheckResult.reject("账号存在风险，暂不能下单") : CheckResult.ok();
        }
    }

    static class StockCheck extends Handler {
        private final Map<String, Integer> stock;

        StockCheck(Map<String, Integer> stock) { this.stock = stock; }

        String name() { return "库存"; }

        CheckResult check(OrderRequest r) {
            return stock.getOrDefault(r.sku(), 0) < r.quantity() ? CheckResult.reject("库存不足") : CheckResult.ok();
        }
    }

    static class PurchaseLimitCheck extends Handler {
        private final int limit;

        PurchaseLimitCheck(int limit) { this.limit = limit; }

        String name() { return "限购"; }

        CheckResult check(OrderRequest r) {
            return r.quantity() > limit ? CheckResult.reject("每人限购 " + limit + " 件") : CheckResult.ok();
        }
    }

    static void check(boolean ok, String what) {
        if (!ok) throw new AssertionError("❌ " + what);
        System.out.println("  ✅ " + what);
    }

    static CheckResult run(Handler head, OrderRequest req) {
        List<String> trace = new ArrayList<>();
        CheckResult r = head.handle(req, trace);
        System.out.printf("  %s 买 %s × %d：经过 %s → %s%n", req.userId(), req.sku(), req.quantity(), String.join(" → ", trace), r.passed() ? "通过" : "拒绝：" + r.reason());
        return r;
    }

    public static void main(String[] args) {
        Handler head = new ParamCheck();
        head.then(new BlacklistCheck(Set.of("bad-guy")))
                .then(new StockCheck(Map.of("SKU-1", 100, "SKU-2", 1)))
                .then(new PurchaseLimitCheck(5));

        check(run(head, new OrderRequest("u1", "SKU-1", 2, "1.1.1.1")).passed(), "正常订单走完整条链");
        check(!run(head, new OrderRequest("bad-guy", "SKU-1", 1, "6.6.6.6")).passed(), "黑名单用户在第二关就被拦下，后面的检查不再执行");
        check(run(head, new OrderRequest("u1", "SKU-2", 3, "1.1.1.1")).reason().equals("库存不足"), "库存不足");
        check(run(head, new OrderRequest("u1", "SKU-1", 9, "1.1.1.1")).reason().contains("限购"), "超过限购");

        System.out.println();
        System.out.println("  双十一临时加一道「同一 IP 每秒最多 1 单」？新写一个 Handler 插进链里即可：");
        Handler ipLimit = new Handler() {
            String name() { return "IP 限流"; }

            CheckResult check(OrderRequest r) {
                return r.ip().startsWith("6.6.") ? CheckResult.reject("请求太频繁") : CheckResult.ok();
            }
        };
        Handler head2 = new ParamCheck();
        head2.then(ipLimit).then(new StockCheck(Map.of("SKU-1", 100)));
        check(!run(head2, new OrderRequest("u9", "SKU-1", 1, "6.6.0.1")).passed(), "新检查插在第二位，其他检查代码没动");
    }
}
