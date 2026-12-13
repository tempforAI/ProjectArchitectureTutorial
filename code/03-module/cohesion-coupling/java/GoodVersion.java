import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/**
 * 正面教材：把 BadVersion 里的上帝类按「职责」拆开，并且让它们只通过接口说话。
 *
 * 运行：java GoodVersion.java
 *
 * 拆分思路（每个类只有一个「被修改的理由」）：
 *   PriceCalculator      只管算钱：纯计算，不碰数据库、不发消息  → 高内聚，随便测、随便复用
 *   Inventory            只管库存：接口，具体存在哪里调用方不关心 → 低耦合
 *   OrderRepository      只管保存订单：接口
 *   Notifier             只管通知：接口，短信、微信、邮件各是一个实现
 *   PlaceOrderService    只管「下单流程」这件事：按顺序调用上面几位，自己不做具体活
 */
public class GoodVersion {

    // ---------------- 数据 ----------------

    /** 购物车里的一行：哪个商品、买几件、单价（单位：分，用整数避免小数误差） */
    record OrderItem(String sku, int quantity, long unitPriceCents) {
        long subtotal() {
            return unitPriceCents * quantity;
        }
    }

    enum MemberLevel {
        NORMAL(100), SILVER(95), GOLD(90);

        final int percent;

        MemberLevel(int percent) {
            this.percent = percent;
        }
    }

    record Order(String id, String userId, List<OrderItem> items, long totalCents) {
    }

    // ---------------- 1. 算钱：一个纯粹的计算类 ----------------

    /** 只做一件事：给定商品、会员等级、优惠券，算出应付金额。没有任何外部依赖。 */
    static class PriceCalculator {
        long total(List<OrderItem> items, MemberLevel level, String coupon) {
            long sum = items.stream().mapToLong(OrderItem::subtotal).sum();
            long afterDiscount = sum * level.percent / 100;
            if ("MINUS20".equals(coupon) && afterDiscount >= 10000) {
                afterDiscount -= 2000;
            }
            return afterDiscount;
        }
    }

    // ---------------- 2. 对外依赖：全部用接口表示 ----------------

    interface Inventory {
        boolean has(String sku, int quantity);

        void deduct(String sku, int quantity);
    }

    interface OrderRepository {
        String nextId();

        void save(Order order);
    }

    interface Notifier {
        void orderPlaced(Order order);
    }

    // ---------------- 3. 流程编排：只负责「先做什么、后做什么」 ----------------

    static class PlaceOrderService {
        private final Inventory inventory;
        private final PriceCalculator calculator;
        private final OrderRepository repository;
        private final Notifier notifier;

        // 依赖从外面传进来（依赖注入），而不是在里面 new。换实现时，这个类一行都不用改。
        PlaceOrderService(Inventory inventory, PriceCalculator calculator,
                          OrderRepository repository, Notifier notifier) {
            this.inventory = inventory;
            this.calculator = calculator;
            this.repository = repository;
            this.notifier = notifier;
        }

        Order place(String userId, MemberLevel level, List<OrderItem> items, String coupon) {
            if (items.isEmpty()) {
                throw new IllegalArgumentException("购物车是空的");
            }
            for (OrderItem item : items) {
                if (!inventory.has(item.sku(), item.quantity())) {
                    throw new IllegalStateException(item.sku() + " 库存不足");
                }
            }
            long total = calculator.total(items, level, coupon);
            items.forEach(i -> inventory.deduct(i.sku(), i.quantity()));
            Order order = new Order(repository.nextId(), userId, List.copyOf(items), total);
            repository.save(order);
            notifier.orderPlaced(order);
            return order;
        }
    }

    // ---------------- 4. 接口的具体实现（可以随时替换） ----------------

    static class InMemoryInventory implements Inventory {
        final Map<String, Integer> stock = new HashMap<>();

        InMemoryInventory(Map<String, Integer> init) {
            stock.putAll(init);
        }

        public boolean has(String sku, int quantity) {
            return stock.getOrDefault(sku, 0) >= quantity;
        }

        public void deduct(String sku, int quantity) {
            stock.merge(sku, -quantity, Integer::sum);
        }
    }

    static class InMemoryOrderRepository implements OrderRepository {
        final List<Order> saved = new ArrayList<>();

        public String nextId() {
            return "O" + (saved.size() + 1);
        }

        public void save(Order order) {
            saved.add(order);
        }
    }

    static class SmsNotifier implements Notifier {
        public void orderPlaced(Order order) {
            System.out.println("    📱 [短信] 订单 " + order.id() + " 已创建，金额 " + order.totalCents() / 100.0 + " 元");
        }
    }

    /** 新需求：微信通知。只需要新增这一个类，其他代码一行不改。 */
    static class WeChatNotifier implements Notifier {
        public void orderPlaced(Order order) {
            System.out.println("    💬 [微信模板消息] 您的订单 " + order.id() + " 已创建");
        }
    }

    /** 测试专用：什么也不发，只记下「被通知过几次」 */
    static class FakeNotifier implements Notifier {
        final List<String> received = new ArrayList<>();

        public void orderPlaced(Order order) {
            received.add(order.id());
        }
    }

    // ---------------- 演示 + 自检 ----------------

    static int passed = 0;

    static void check(boolean ok, String what) {
        if (!ok) {
            throw new AssertionError("❌ 检查失败：" + what);
        }
        passed++;
        System.out.println("  ✅ " + what);
    }

    static List<OrderItem> cart() {
        return List.of(new OrderItem("SKU-APPLE", 4, 500), new OrderItem("SKU-MILK", 1, 1200));
    }

    public static void main(String[] args) {
        System.out.println("场景 1：单独测「算钱」，不需要数据库、不会发短信");
        PriceCalculator calc = new PriceCalculator();
        check(calc.total(cart(), MemberLevel.GOLD, null) == 2880, "金卡 9 折：3200 分 → 2880 分");
        check(calc.total(cart(), MemberLevel.NORMAL, "MINUS20") == 3200, "不满 100 元，满减券不生效");
        List<OrderItem> big = List.of(new OrderItem("SKU-MILK", 10, 1200));
        check(calc.total(big, MemberLevel.SILVER, "MINUS20") == 9400, "银卡 95 折后 11400 分，再减 2000 分 = 9400 分");

        System.out.println();
        System.out.println("场景 2：正常下单（短信通知）");
        InMemoryInventory inventory = new InMemoryInventory(Map.of("SKU-APPLE", 10, "SKU-MILK", 2));
        InMemoryOrderRepository repo = new InMemoryOrderRepository();
        PlaceOrderService service = new PlaceOrderService(inventory, calc, repo, new SmsNotifier());
        Order o1 = service.place("u1", MemberLevel.GOLD, cart(), null);
        check(o1.totalCents() == 2880 && inventory.stock.get("SKU-APPLE") == 6, "订单金额正确，苹果库存 10 → 6");

        System.out.println();
        System.out.println("场景 3：产品经理说「改成微信通知」：只换一个参数，PlaceOrderService 零改动");
        PlaceOrderService wechat = new PlaceOrderService(inventory, calc, repo, new WeChatNotifier());
        wechat.place("u1", MemberLevel.NORMAL, List.of(new OrderItem("SKU-APPLE", 1, 500)), null);
        check(repo.saved.size() == 2, "第二笔订单已保存");

        System.out.println();
        System.out.println("场景 4：测试下单流程：用假的通知器，不花一分钱");
        FakeNotifier fake = new FakeNotifier();
        PlaceOrderService testService = new PlaceOrderService(
                new InMemoryInventory(Map.of("SKU-MILK", 1)), calc, new InMemoryOrderRepository(), fake);
        try {
            testService.place("u2", MemberLevel.NORMAL, List.of(new OrderItem("SKU-MILK", 5, 1200)), null);
            check(false, "库存不足时应该报错");
        } catch (IllegalStateException e) {
            check(e.getMessage().contains("库存不足") && fake.received.isEmpty(), "库存不足时报错，并且没有发出任何通知");
        }

        System.out.println();
        System.out.println("全部 " + passed + " 项检查通过 🎉");
    }
}
