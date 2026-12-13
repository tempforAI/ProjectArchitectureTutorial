import java.util.ArrayList;
import java.util.EnumMap;
import java.util.List;
import java.util.Map;

/**
 * 状态机（State Machine）：订单状态流转
 *
 * 痛点：订单有 待付款、已付款、已发货、已完成、已取消 几种状态。
 *       代码里到处是 if (status == PAID && ...)：「已发货的订单还能取消吗？」「未付款能发货吗？」
 *       规则散落在十几个方法里，某个地方漏判一次，就会出现「已取消的订单被发货了」这种事故。
 * 做法：把「在什么状态下，发生什么事件，变成什么状态」写成一张表。所有状态变化都必须查这张表。
 *
 * 运行：java StateMachineDemo.java
 */
public class StateMachineDemo {

    enum Status { CREATED, PAID, SHIPPED, COMPLETED, CANCELLED }

    enum Event { PAY, SHIP, CONFIRM, CANCEL }

    /** 一条转移规则：从哪个状态、遇到哪个事件、变成哪个状态，以及变化时要顺带做的事 */
    record Transition(Status from, Event event, Status to, String sideEffect) {
    }

    /** 状态机：本质就是一张转移表 + 一个「查表并执行」的方法 */
    static class OrderStateMachine {
        private final Map<Status, Map<Event, Transition>> table = new EnumMap<>(Status.class);

        OrderStateMachine add(Status from, Event e, Status to, String sideEffect) {
            table.computeIfAbsent(from, k -> new EnumMap<>(Event.class)).put(e, new Transition(from, e, to, sideEffect));
            return this;
        }

        Transition fire(Status current, Event e) {
            Transition t = table.getOrDefault(current, Map.of()).get(e);
            if (t == null) {
                throw new IllegalStateException("订单状态为 " + current + " 时不能执行 " + e);
            }
            return t;
        }

        /** 当前状态下允许做哪些操作（前端可以据此决定显示哪些按钮） */
        List<Event> allowed(Status current) {
            return new ArrayList<>(table.getOrDefault(current, Map.of()).keySet());
        }
    }

    /** 订单只通过状态机改状态，自己不写任何 if (status == ...) */
    static class Order {
        final String id;
        Status status = Status.CREATED;
        final List<String> history = new ArrayList<>();
        private final OrderStateMachine sm;

        Order(String id, OrderStateMachine sm) {
            this.id = id;
            this.sm = sm;
        }

        void on(Event e) {
            Transition t = sm.fire(status, e);
            history.add(status + " --" + e + "--> " + t.to() + (t.sideEffect().isEmpty() ? "" : "（" + t.sideEffect() + "）"));
            status = t.to();
        }
    }

    static OrderStateMachine orderRules() {
        return new OrderStateMachine()
                .add(Status.CREATED, Event.PAY, Status.PAID, "扣减库存")
                .add(Status.CREATED, Event.CANCEL, Status.CANCELLED, "释放锁定的库存")
                .add(Status.PAID, Event.SHIP, Status.SHIPPED, "生成物流单")
                .add(Status.PAID, Event.CANCEL, Status.CANCELLED, "原路退款")
                .add(Status.SHIPPED, Event.CONFIRM, Status.COMPLETED, "发放积分");
    }

    static void check(boolean ok, String what) {
        if (!ok) throw new AssertionError("❌ " + what);
        System.out.println("  ✅ " + what);
    }

    public static void main(String[] args) {
        OrderStateMachine sm = orderRules();

        Order o1 = new Order("O1", sm);
        o1.on(Event.PAY);
        o1.on(Event.SHIP);
        o1.on(Event.CONFIRM);
        o1.history.forEach(h -> System.out.println("    " + h));
        check(o1.status == Status.COMPLETED, "正常流程：待付款 → 已付款 → 已发货 → 已完成");

        Order o2 = new Order("O2", sm);
        o2.on(Event.PAY);
        o2.on(Event.CANCEL);
        check(o2.history.get(1).contains("原路退款"), "已付款再取消：自动带上「原路退款」");

        try {
            o2.on(Event.SHIP);
        } catch (IllegalStateException e) {
            check(true, "已取消的订单不能发货：" + e.getMessage());
        }
        try {
            new Order("O3", sm).on(Event.SHIP);
        } catch (IllegalStateException e) {
            check(true, "没付款不能发货：" + e.getMessage());
        }
        check(sm.allowed(Status.SHIPPED).equals(List.of(Event.CONFIRM)), "已发货时，页面上只显示「确认收货」按钮");
    }
}
