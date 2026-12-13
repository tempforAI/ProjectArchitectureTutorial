import java.io.PrintStream;
import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/**
 * TCC 骨架（Try - Confirm - Cancel），单文件可运行：java TccDemo.java
 *
 * 对应正文：chapters/05-distributed/04-distributed-transactions.md 的 5.4.6 节
 *
 * 这不是一个能直接上生产的框架（生产上用 Seata 的 TCC 模式，或者自研），
 * 而是把 TCC 每个参与方必须处理的三件事写清楚：
 * 1. 幂等：Confirm、Cancel 可能被重复调用
 * 2. 空回滚：Try 根本没执行（比如 Try 的请求丢了），Cancel 却来了，要能正常返回
 * 3. 悬挂：Cancel 先到、Try 后到（Try 的请求在网络里堵了很久），Try 不能再执行，否则资源被冻结后永远没人释放
 *
 * 做法都一样：每个参与方一张「事务记录表」，按全局事务号 xid 记下 TRIED / CONFIRMED / CANCELLED。
 */
public class TccDemo {

    record TxRecord(String state, int amount) {}

    /** 账户服务的 TCC 参与方：Try 冻结金额，Confirm 扣掉冻结的金额，Cancel 解冻 */
    static class Account {
        final String name;
        int balance;        // 可用余额
        int frozen = 0;     // 冻结金额：Try 阶段预留的资源，别人用不了
        final Map<String, TxRecord> tx = new HashMap<>();   // 事务记录表：xid → (状态, 金额)

        Account(String name, int balance) {
            this.name = name;
            this.balance = balance;
        }

        boolean tryFreeze(String xid, int amount) {
            TxRecord r = tx.get(xid);
            if (r != null && r.state().equals("CANCELLED")) {
                System.out.printf("   [%s] Try  %s：已经回滚过了，拒绝执行（防悬挂）%n", name, xid);
                return false;
            }
            if (r != null) {
                System.out.printf("   [%s] Try  %s：重复调用，直接返回（幂等）%n", name, xid);
                return true;
            }
            if (balance < amount) {
                System.out.printf("   [%s] Try  %s：余额不足%n", name, xid);
                return false;
            }
            balance -= amount;
            frozen += amount;
            tx.put(xid, new TxRecord("TRIED", amount));
            System.out.printf("   [%s] Try  %s：冻结 %d，可用 %d，冻结 %d%n", name, xid, amount, balance, frozen);
            return true;
        }

        void confirm(String xid) {
            TxRecord r = tx.get(xid);
            if (r == null || !r.state().equals("TRIED")) {
                System.out.printf("   [%s] Confirm %s：状态是 %s，直接返回（幂等）%n", name, xid, r == null ? "无记录" : r.state());
                return;
            }
            frozen -= r.amount();                 // 冻结的钱真正扣掉
            tx.put(xid, new TxRecord("CONFIRMED", r.amount()));
            System.out.printf("   [%s] Confirm %s：扣掉冻结的 %d，可用 %d，冻结 %d%n", name, xid, r.amount(), balance, frozen);
        }

        void cancel(String xid) {
            TxRecord r = tx.get(xid);
            if (r == null) {
                // 空回滚：Try 没执行过。记一笔 CANCELLED，后面迟到的 Try 看到它就不会执行
                tx.put(xid, new TxRecord("CANCELLED", 0));
                System.out.printf("   [%s] Cancel %s：没有 Try 记录，空回滚，记下 CANCELLED%n", name, xid);
                return;
            }
            if (!r.state().equals("TRIED")) {
                System.out.printf("   [%s] Cancel %s：状态是 %s，直接返回（幂等）%n", name, xid, r.state());
                return;
            }
            balance += r.amount();
            frozen -= r.amount();
            tx.put(xid, new TxRecord("CANCELLED", r.amount()));
            System.out.printf("   [%s] Cancel %s：解冻 %d，可用 %d，冻结 %d%n", name, xid, r.amount(), balance, frozen);
        }
    }

    record Part(Account account, int amount) {}

    /** 事务协调者：所有参与方 Try 都成功才 Confirm，任何一个失败就全部 Cancel */
    static void transfer(String xid, List<Part> parts) {
        boolean ok = true;
        for (Part p : parts) {
            if (!p.account().tryFreeze(xid, p.amount())) {
                ok = false;
                break;
            }
        }
        if (ok) {
            for (Part p : parts) p.account().confirm(xid);   // 真实框架里 Confirm 失败会一直重试，所以 Confirm 必须幂等
            System.out.println("   → 全部 Confirm");
        } else {
            for (Part p : parts) p.account().cancel(xid);    // 包括没执行 Try 的参与方：它们会走「空回滚」
            System.out.println("   → 全部 Cancel");
        }
    }

    static void title(String t) {
        System.out.println("\n" + "=".repeat(60) + "\n" + t + "\n" + "=".repeat(60));
    }

    public static void main(String[] args) {
        System.setOut(new PrintStream(System.out, true, StandardCharsets.UTF_8));
        Account wallet = new Account("余额账户", 500);
        Account coupon = new Account("购物金账户", 50);

        title("1) 正常：用 80 元余额 + 20 元购物金买东西");
        transfer("tx-1", List.of(new Part(wallet, 80), new Part(coupon, 20)));

        title("2) 购物金不够：第二个参与方 Try 失败，所有参与方 Cancel");
        transfer("tx-2", List.of(new Part(wallet, 100), new Part(coupon, 999)));

        title("3) Confirm 被重复调用（协调者没收到应答，又发了一次）");
        wallet.confirm("tx-1");

        title("4) 空回滚 + 防悬挂：Try 的请求堵在网络里，协调者超时后先发了 Cancel");
        wallet.cancel("tx-3");          // Cancel 先到：没有 Try 记录
        wallet.tryFreeze("tx-3", 60);   // 迟到的 Try：必须拒绝，否则这 60 元会被永远冻结

        System.out.printf("%n最终：余额账户 可用 %d 冻结 %d；购物金账户 可用 %d 冻结 %d%n",
                wallet.balance, wallet.frozen, coupon.balance, coupon.frozen);
    }
}
