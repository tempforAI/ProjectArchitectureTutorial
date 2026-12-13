import java.io.PrintStream;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;

/**
 * 两阶段提交（2PC）骨架，单文件可运行：java TwoPhaseCommitDemo.java
 *
 * 对应正文：chapters/05-distributed/04-distributed-transactions.md 的 5.4.4 节
 *
 * 真实世界里 2PC 由数据库和事务管理器实现：MySQL 的 XA 事务（XA START / XA PREPARE / XA COMMIT），
 * Java 里的 JTA（Atomikos、Narayana），Seata 的 XA 模式。你一般不会自己写协调者。
 * 这个骨架只是把协议过程和它的软肋演示出来：
 * 1. 第一阶段（准备）：协调者问每个参与者「你能提交吗？」参与者把事情做完但不提交，锁住资源，投票
 * 2. 第二阶段（提交 / 回滚）：全部投赞成票才提交，有一个反对就全部回滚
 * 3. 软肋：参与者投了赞成票以后，只能等协调者的决定。协调者这时挂了，参与者就一直锁着资源，进退两难（同步阻塞）
 */
public class TwoPhaseCommitDemo {

    static class Participant {
        final String name;
        final boolean canCommit;
        String state = "INIT";     // INIT → PREPARED → COMMITTED / ROLLED_BACK
        boolean locked = false;    // 准备阶段开始锁资源，第二阶段结束才释放

        Participant(String name, boolean canCommit) {
            this.name = name;
            this.canCommit = canCommit;
        }

        Participant(String name) {
            this(name, true);
        }

        boolean prepare(String xid) {
            if (!canCommit) {
                System.out.printf("   [%s] 准备 %s：做不了（比如库存不足），投反对票%n", name, xid);
                return false;
            }
            locked = true;         // 相当于 XA PREPARE：改动写进日志、行锁不释放
            state = "PREPARED";
            System.out.printf("   [%s] 准备 %s：已经做完但没提交，锁住资源，投赞成票%n", name, xid);
            return true;
        }

        void commit(String xid) {
            state = "COMMITTED";
            locked = false;
            System.out.printf("   [%s] 提交 %s，释放锁%n", name, xid);
        }

        void rollback(String xid) {
            if (state.equals("PREPARED")) {
                System.out.printf("   [%s] 回滚 %s，释放锁%n", name, xid);
            } else {
                System.out.printf("   [%s] 回滚 %s：没有准备过，什么也不用做%n", name, xid);
            }
            state = "ROLLED_BACK";
            locked = false;
        }
    }

    static class Coordinator {
        final boolean crashAfterPrepare;

        Coordinator(boolean crashAfterPrepare) {
            this.crashAfterPrepare = crashAfterPrepare;
        }

        Coordinator() {
            this(false);
        }

        void run(String xid, List<Participant> participants) {
            System.out.println("   第一阶段：问所有参与者能不能提交");
            List<Boolean> votes = new ArrayList<>();
            for (Participant p : participants) {
                boolean ok = p.prepare(xid);
                votes.add(ok);
                if (!ok) break;    // 有一个反对，后面的就不用问了
            }
            if (crashAfterPrepare) {
                System.out.println("   协调者在发出决定之前宕机了！");
                return;
            }
            if (!votes.contains(false) && votes.size() == participants.size()) {
                System.out.println("   第二阶段：全部赞成 → 提交");
                for (Participant p : participants) p.commit(xid);
            } else {
                System.out.println("   第二阶段：有人反对 → 全部回滚");
                for (Participant p : participants) p.rollback(xid);
            }
        }
    }

    static void title(String t) {
        System.out.println("\n" + "=".repeat(60) + "\n" + t + "\n" + "=".repeat(60));
    }

    public static void main(String[] args) {
        System.setOut(new PrintStream(System.out, true, StandardCharsets.UTF_8));

        title("1) 正常：订单库、库存库都能提交");
        new Coordinator().run("xa-1", List.of(new Participant("订单库"), new Participant("库存库")));

        title("2) 库存库投反对票：全部回滚");
        new Coordinator().run("xa-2", List.of(new Participant("订单库"), new Participant("库存库", false)));

        title("3) 协调者在第一阶段之后宕机：参与者卡住");
        List<Participant> ps = List.of(new Participant("订单库"), new Participant("库存库"));
        new Coordinator(true).run("xa-3", ps);
        for (Participant p : ps) {
            System.out.printf("   [%s] 状态 %s，锁%s：不知道该提交还是回滚，只能等协调者恢复%n",
                    p.name, p.state, p.locked ? "还没释放" : "已释放");
        }
        System.out.println("   ← 这就是 2PC 的同步阻塞：被锁住的行，其他事务都得排队等");
    }
}
