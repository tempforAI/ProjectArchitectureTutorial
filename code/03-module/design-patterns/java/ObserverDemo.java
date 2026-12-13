import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.function.Consumer;

/**
 * 观察者模式（Observer）：下单后通知
 *
 * 痛点：下单成功后要发短信、加积分、通知仓库备货、更新推荐系统……
 *       每加一件事，就要改一次下单代码，下单服务依赖的东西越来越多；
 *       而且「加积分」出了异常，不应该让整个下单失败。
 * 做法：下单服务只「发布」一个事件：订单已创建。谁关心，谁来「订阅」。
 *       发布者不知道有多少个订阅者，也不知道它们做什么。
 *
 * 运行：java ObserverDemo.java
 */
public class ObserverDemo {

    /** 事件：描述「已经发生的一件事」，用过去时命名 */
    record OrderPlaced(String orderId, String userId, long amountCents) {
    }

    /** 一个极简的事件总线（Spring 里对应 ApplicationEventPublisher + @EventListener） */
    static class EventBus {
        private final Map<String, Consumer<OrderPlaced>> listeners = new LinkedHashMap<>();
        final List<String> errors = new ArrayList<>();

        void subscribe(String name, Consumer<OrderPlaced> listener) {
            listeners.put(name, listener);
        }

        void publish(OrderPlaced event) {
            for (Map.Entry<String, Consumer<OrderPlaced>> e : listeners.entrySet()) {
                try {
                    e.getValue().accept(event);
                } catch (RuntimeException ex) {
                    // 一个订阅者出错，不影响其他订阅者，也不影响下单本身
                    errors.add(e.getKey() + "：" + ex.getMessage());
                    System.out.println("    ⚠️ 订阅者「" + e.getKey() + "」出错，已记录，稍后重试：" + ex.getMessage());
                }
            }
        }
    }

    /** 下单服务：只依赖事件总线，完全不知道下单后会发生哪些事 */
    static class OrderService {
        private final EventBus bus;
        private int seq = 0;

        OrderService(EventBus bus) {
            this.bus = bus;
        }

        String place(String userId, long amount) {
            String orderId = "O" + (++seq);
            System.out.println("  🛒 订单 " + orderId + " 已保存");
            bus.publish(new OrderPlaced(orderId, userId, amount));
            return orderId;
        }
    }

    static void check(boolean ok, String what) {
        if (!ok) throw new AssertionError("❌ " + what);
        System.out.println("  ✅ " + what);
    }

    public static void main(String[] args) {
        EventBus bus = new EventBus();
        Map<String, Long> points = new LinkedHashMap<>();
        List<String> sms = new ArrayList<>();

        bus.subscribe("短信通知", e -> {
            sms.add(e.userId());
            System.out.println("    📱 短信：订单 " + e.orderId() + " 已创建");
        });
        bus.subscribe("积分", e -> {
            points.merge(e.userId(), e.amountCents() / 100, Long::sum);
            System.out.println("    🎁 积分 +" + e.amountCents() / 100);
        });
        bus.subscribe("仓库备货", e -> {
            if (e.amountCents() > 1_000_000) {
                throw new IllegalStateException("仓库系统超时");
            }
            System.out.println("    📦 通知仓库备货");
        });

        OrderService service = new OrderService(bus);
        service.place("u1", 25800);
        check(sms.size() == 1 && points.get("u1") == 258, "一次下单，三个订阅者各自完成自己的事");

        System.out.println();
        System.out.println("  新需求：下单后更新推荐系统。只需要再订阅一个，OrderService 不用改：");
        List<String> recommend = new ArrayList<>();
        bus.subscribe("推荐系统", e -> recommend.add(e.orderId()));
        service.place("u2", 2_000_000);
        check(recommend.size() == 1, "推荐系统收到了事件");
        check(bus.errors.size() == 1 && points.get("u2") == 20000, "仓库系统超时，但订单照样成功，积分也照样加了");
    }
}
