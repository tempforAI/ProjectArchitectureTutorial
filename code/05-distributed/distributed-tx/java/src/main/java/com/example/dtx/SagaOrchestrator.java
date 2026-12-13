package com.example.dtx;

import com.example.dtx.Dbs.Db;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.jdbc.support.GeneratedKeyHolder;
import org.springframework.jdbc.support.KeyHolder;
import org.springframework.stereotype.Service;

import java.sql.PreparedStatement;
import java.sql.Statement;
import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.function.Function;

/**
 * 方案二：Saga（编排式）
 *
 * 下单要依次调用四个服务：订单服务建单 → 库存服务扣库存 → 账户服务扣款 → 物流服务建运单，最后确认订单。
 * 每一步都是各自数据库里的本地事务，提交了就是提交了。某一步失败，就倒着执行前面每一步的补偿动作。
 *
 * 几条规矩（正文 5.4 详细讲）：
 *  1. 每一步、每个补偿都要幂等：用 sagaId 当幂等键，写流水表（5.3 的做法）。
 *  2. 失败的那一步也要补偿：调用超时时，你不知道对方到底做没做。没做的，补偿时发现没有流水，就是「空补偿」。
 *  3. 每一步都写 saga_log：编排器挂了，重启后能从日志知道走到哪一步、该继续还是该补偿。
 *  4. 补偿不能失败：失败就重试，重试多次还不行就报警，人工处理。
 */
@Service
public class SagaOrchestrator {

    public static class StepFailed extends RuntimeException {
        public StepFailed(String m) {
            super(m);
        }
    }

    public record Ctx(String sagaId, long userId, long productId, int quantity, int amount, String failAt) {}

    /** 一个步骤：名字、执行动作、补偿动作。动作返回一句说明，失败抛 StepFailed */
    record Step(String name, Function<Ctx, String> execute, Function<Ctx, String> compensate) {}

    private final Dbs dbs;
    private final List<Step> steps;

    public SagaOrchestrator(Dbs dbs) {
        this.dbs = dbs;
        // 编排表：编排器按顺序执行，失败时倒序补偿
        this.steps = List.of(
                new Step("创建订单", this::createOrder, this::cancelOrder),
                new Step("扣库存", this::deductStock, this::returnStock),
                new Step("扣款", this::pay, this::refund),
                new Step("创建运单", this::createShipment, this::cancelShipment));
    }

    // ------------------------------------------------------------------ 订单服务
    private String createOrder(Ctx c) {
        KeyHolder kh = new GeneratedKeyHolder();
        dbs.order.jdbc().update(con -> {
            PreparedStatement ps = con.prepareStatement(
                    "INSERT INTO orders(user_id, amount, status, kind, saga_id) VALUES (?, ?, 'PENDING', 'saga', ?)",
                    Statement.RETURN_GENERATED_KEYS);
            ps.setLong(1, c.userId());
            ps.setInt(2, c.amount());
            ps.setString(3, c.sagaId());
            return ps;
        }, kh);
        return "订单 " + kh.getKey().longValue() + " 待确认";
    }

    private String cancelOrder(Ctx c) {
        int n = dbs.order.jdbc().update("UPDATE orders SET status = 'CANCELLED' WHERE saga_id = ? AND status = 'PENDING'",
                c.sagaId());
        return n == 1 ? "订单已取消" : "空补偿：没有待确认的订单";
    }

    // ------------------------------------------------------------------ 库存服务（流水表 + 本地事务，保证幂等）
    private String deductStock(Ctx c) {
        if (c.failAt().equals("inventory")) throw new StepFailed("库存服务不可用");
        return localTx(dbs.inventory, "已经扣过了（幂等）", () -> {
            dbs.inventory.jdbc().update("INSERT INTO stock_log VALUES (?, 'DEDUCT', ?, ?)", c.sagaId(), c.productId(), c.quantity());
            int n = dbs.inventory.jdbc().update(
                    "UPDATE stock SET available = available - ? WHERE product_id = ? AND available >= ?",
                    c.quantity(), c.productId(), c.quantity());
            if (n == 0) throw new StepFailed("库存不足");    // 抛出去，事务回滚，流水也不会留下
            return "库存 -" + c.quantity();
        });
    }

    private String returnStock(Ctx c) {
        Integer deducted = Dbs.one(dbs.inventory, "SELECT quantity FROM stock_log WHERE saga_id = ? AND type = 'DEDUCT'", c.sagaId());
        if (deducted == null) return "空补偿：没有扣减记录";       // 扣库存那一步根本没做成
        return localTx(dbs.inventory, "已经回补过了（幂等）", () -> {
            dbs.inventory.jdbc().update("INSERT INTO stock_log VALUES (?, 'RETURN', ?, ?)", c.sagaId(), c.productId(), deducted);
            dbs.inventory.jdbc().update("UPDATE stock SET available = available + ? WHERE product_id = ?", deducted, c.productId());
            return "库存 +" + deducted;
        });
    }

    // ------------------------------------------------------------------ 账户服务
    private String pay(Ctx c) {
        if (c.failAt().equals("payment")) throw new StepFailed("账户服务不可用");
        String r = localTx(dbs.account, "已经扣过了（幂等）", () -> {
            dbs.account.jdbc().update("INSERT INTO account_log VALUES (?, 'PAY', ?, ?)", c.sagaId(), c.userId(), c.amount());
            int n = dbs.account.jdbc().update("UPDATE account SET balance = balance - ? WHERE user_id = ? AND balance >= ?",
                    c.amount(), c.userId(), c.amount());
            if (n == 0) throw new StepFailed("余额不足");
            return "余额 -" + c.amount();
        });
        // 钱已经扣了，但响应在路上丢了。编排器只看到「超时」
        if (c.failAt().equals("payment_timeout")) throw new StepFailed("调用超时（其实已经扣款成功）");
        return r;
    }

    private String refund(Ctx c) {
        Integer paid = Dbs.one(dbs.account, "SELECT amount FROM account_log WHERE saga_id = ? AND type = 'PAY'", c.sagaId());
        if (paid == null) return "空补偿：没有扣款记录";
        return localTx(dbs.account, "已经退过了（幂等）", () -> {
            dbs.account.jdbc().update("INSERT INTO account_log VALUES (?, 'REFUND', ?, ?)", c.sagaId(), c.userId(), paid);
            dbs.account.jdbc().update("UPDATE account SET balance = balance + ? WHERE user_id = ?", paid, c.userId());
            return "余额 +" + paid;
        });
    }

    // ------------------------------------------------------------------ 物流服务（演示里没有自己的库）
    private String createShipment(Ctx c) {
        if (c.failAt().equals("shipping")) throw new StepFailed("收货地址不在配送范围");
        return "运单已创建";
    }

    private String cancelShipment(Ctx c) {
        return "空补偿：运单没有创建";
    }

    /** 在某个服务自己的库里开一个本地事务；流水表主键冲突说明重复调用，返回 duplicateMessage */
    private static String localTx(Db db, String duplicateMessage, java.util.function.Supplier<String> body) {
        try {
            return db.tx().execute(status -> body.get());
        } catch (DuplicateKeyException e) {
            return duplicateMessage;
        }
    }

    // ------------------------------------------------------------------ 编排器
    private String log(Ctx c, String step, String action, String result, String detail) {
        dbs.order.jdbc().update("INSERT INTO saga_log(saga_id, step, action, result, detail) VALUES (?, ?, ?, ?, ?)",
                c.sagaId(), step, action, result, detail);
        return (action.equals("EXECUTE") ? "执行" : "补偿") + " " + step + "：" + result + "，" + detail;
    }

    public Map<String, Object> run(long userId, long productId, int quantity, int amount, String failAt) {
        Ctx c = new Ctx(UUID.randomUUID().toString().replace("-", ""), userId, productId, quantity, amount, failAt);
        List<String> trace = new ArrayList<>();
        List<Step> done = new ArrayList<>();          // 已经「尝试过」的步骤（含失败的那一步），补偿时倒着来
        for (Step step : steps) {
            done.add(step);
            try {
                trace.add(log(c, step.name(), "EXECUTE", "OK", step.execute().apply(c)));
            } catch (StepFailed e) {
                trace.add(log(c, step.name(), "EXECUTE", "FAILED", e.getMessage()));
                Collections.reverse(done);
                for (Step s : done) {
                    // 真实系统里，补偿失败要重试（指数退避），多次失败报警转人工；这里的补偿不会失败
                    trace.add(log(c, s.name(), "COMPENSATE", "OK", s.compensate().apply(c)));
                }
                return result(c, "COMPENSATED", trace);
            }
        }
        dbs.order.jdbc().update("UPDATE orders SET status = 'CONFIRMED' WHERE saga_id = ?", c.sagaId());
        trace.add("全部成功：订单已确认");
        return result(c, "COMPLETED", trace);
    }

    private static Map<String, Object> result(Ctx c, String status, List<String> trace) {
        var m = new LinkedHashMap<String, Object>();
        m.put("sagaId", c.sagaId());
        m.put("status", status);
        m.put("trace", trace);
        return m;
    }

    public Map<String, Object> state() {
        var m = new LinkedHashMap<String, Object>();
        m.put("stock", Dbs.one(dbs.inventory, "SELECT available FROM stock WHERE product_id = 100"));
        m.put("balance", Dbs.one(dbs.account, "SELECT balance FROM account WHERE user_id = 1"));
        m.put("confirmedOrders", Dbs.one(dbs.order, "SELECT COUNT(*) FROM orders WHERE kind = 'saga' AND status = 'CONFIRMED'"));
        m.put("cancelledOrders", Dbs.one(dbs.order, "SELECT COUNT(*) FROM orders WHERE kind = 'saga' AND status = 'CANCELLED'"));
        m.put("pendingOrders", Dbs.one(dbs.order, "SELECT COUNT(*) FROM orders WHERE kind = 'saga' AND status = 'PENDING'"));
        return m;
    }
}
