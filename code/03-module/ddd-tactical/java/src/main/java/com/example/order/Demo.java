package com.example.order;

import com.example.order.application.OrderApplicationService;
import com.example.order.application.OrderApplicationService.Item;
import com.example.order.domain.Customer;
import com.example.order.domain.DomainException;
import com.example.order.domain.Ids.CustomerId;
import com.example.order.domain.Ids.ProductId;
import com.example.order.domain.Money;
import com.example.order.domain.Order;
import com.example.order.domain.PricingService;
import com.example.order.infrastructure.InMemoryCustomerRepository;
import com.example.order.infrastructure.InMemoryOrderRepository;
import com.example.order.infrastructure.RecordingEventPublisher;

import java.util.List;

/** 运行：mvn -q compile exec:java */
public class Demo {

    static void tryIt(String what, Runnable r) {
        try {
            r.run();
            System.out.println("  ❓ " + what + "：居然成功了");
        } catch (DomainException e) {
            System.out.println("  🛡️ " + what + " → 被拒绝：" + e.getMessage());
        }
    }

    public static void main(String[] args) {
        var customers = new InMemoryCustomerRepository()
                .add(new Customer(new CustomerId("C1"), "小王", Customer.Level.GOLD))
                .add(new Customer(new CustomerId("C2"), "小李", Customer.Level.NORMAL));
        var orders = new InMemoryOrderRepository();
        var events = new RecordingEventPublisher(true);
        var app = new OrderApplicationService(orders, customers, new PricingService(), events);

        System.out.println("== 1. 金牌会员下单：同一商品加两次会合并，满 199 享 95 折");
        String id = app.placeOrder("C1", List.of(
                new Item("P-COFFEE", "挂耳咖啡", 5900, 2),
                new Item("P-CUP", "保温杯", 12900, 1),
                new Item("P-COFFEE", "挂耳咖啡", 5900, 1))).value();
        Order o = app.load(id);
        o.lines().forEach(l -> System.out.println("    " + l.productName() + " × " + l.quantity() + " = " + l.subtotal()));
        System.out.println("    总额 " + o.total() + "，会员优惠 " + o.discount() + "，应付 " + o.payable());

        System.out.println("\n== 2. 支付：金额必须和应付一致");
        tryIt("少付 1 分", () -> app.pay(id, o.payable().cents() - 1));
        app.pay(id, o.payable().cents());
        System.out.println("  ✅ 支付成功，状态：" + app.load(id).status().label);

        System.out.println("\n== 3. 不变量：聚合根挡住所有不合法的修改");
        tryIt("已支付后再加商品", () -> o.addItem(new ProductId("P-X"), "赠品", Money.cny(100), 1));
        tryIt("空订单直接提交", () -> Order.draft(new CustomerId("C2")).place());
        tryIt("单个商品买 100 件", () -> Order.draft(new CustomerId("C2"))
                .addItem(new ProductId("P-1"), "矿泉水", Money.cny(200), 100));
        tryIt("优惠超过总额", () -> {
            Order d = Order.draft(new CustomerId("C2"));
            d.addItem(new ProductId("P-1"), "矿泉水", Money.cny(200), 1);
            d.applyDiscount(Money.cny(300));
        });
        tryIt("一单 6 万元", () -> app.placeOrder("C2", List.of(new Item("P-TV", "电视", 3_000_000, 2))));
        tryIt("金额是负数", () -> Money.cny(-1));
        try {
            o.lines().clear();
        } catch (UnsupportedOperationException e) {
            System.out.println("  🛡️ 绕过聚合根直接清空订单行 → 被拒绝：lines() 返回的是只读列表");
        }

        System.out.println("\n== 4. 取消已支付的订单：事件里会标记需要退款");
        app.cancel(id, "不想要了");
        tryIt("再取消一次", () -> app.cancel(id, "手滑"));

        System.out.println("\n== 5. 值对象按值比较");
        System.out.println("  Money.cny(100).equals(Money.cny(100)) = " + Money.cny(100).equals(Money.cny(100)));
        System.out.println("  一共发布了 " + events.published.size() + " 个领域事件");
    }
}
