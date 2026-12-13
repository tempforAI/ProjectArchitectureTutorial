package com.example.order.domain;

import com.example.order.domain.DomainEvent.OrderCancelled;
import com.example.order.domain.DomainEvent.OrderPaid;
import com.example.order.domain.DomainEvent.OrderPlaced;
import com.example.order.domain.Ids.CustomerId;
import com.example.order.domain.Ids.OrderId;
import com.example.order.domain.Ids.ProductId;

import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * 聚合根（Aggregate Root）：订单。
 *
 * 聚合 = 一组必须「一起保持正确」的对象（这里是 Order + 若干 OrderLine），聚合根是它唯一的入口。
 * 这个类守住的不变量（任何时候都必须成立的业务规则）：
 *  1. 一个订单最多 20 种商品；同一种商品只占一行（重复加入就合并数量）；
 *  2. 每行数量 1 到 99（由 OrderLine 守住）；
 *  3. 下单时至少要有一行，应付金额不能超过 5 万元；
 *  4. 优惠不能超过商品总额；
 *  5. 只有草稿能改商品；只有已下单能支付，且支付金额必须等于应付金额；
 *  6. 已支付的订单取消时要退款，已取消的订单不能再取消。
 *
 * 注意这里没有一个 public setter。外面想改订单，只能调用带业务含义的方法（addItem、place、pay、cancel），
 * 每个方法在改之前先检查规则。这就是「充血模型」。
 */
public class Order {

    static final int MAX_LINES = 20;
    static final Money MAX_PAYABLE = Money.cny(5_000_000);   // 5 万元

    private final OrderId id;
    private final CustomerId customerId;
    private final Map<ProductId, OrderLine> lines = new LinkedHashMap<>();
    private Money discount = Money.zero();
    private OrderStatus status = OrderStatus.DRAFT;
    private final List<DomainEvent> events = new ArrayList<>();

    private Order(OrderId id, CustomerId customerId) {
        this.id = id;
        this.customerId = customerId;
    }

    /** 工厂方法：创建一个空的草稿订单 */
    public static Order draft(CustomerId customerId) {
        return new Order(OrderId.next(), customerId);
    }

    // ---------------------------------------------------------------- 改商品

    public void addItem(ProductId productId, String name, Money unitPrice, int quantity) {
        mustBe(OrderStatus.DRAFT, "只有草稿订单能修改商品");
        OrderLine existing = lines.get(productId);
        if (existing != null) {
            existing.changeQuantity(existing.quantity() + quantity);   // 同一商品合并成一行
            return;
        }
        if (lines.size() >= MAX_LINES) {
            throw new DomainException("一个订单最多 " + MAX_LINES + " 种商品");
        }
        lines.put(productId, new OrderLine(productId, name, unitPrice, quantity));
    }

    public void changeQuantity(ProductId productId, int quantity) {
        mustBe(OrderStatus.DRAFT, "只有草稿订单能修改商品");
        line(productId).changeQuantity(quantity);
        if (discount.greaterThan(total())) {
            discount = total();   // 数量减少后，优惠也不能超过新的总额
        }
    }

    public void removeItem(ProductId productId) {
        mustBe(OrderStatus.DRAFT, "只有草稿订单能修改商品");
        lines.remove(line(productId).productId());
        if (discount.greaterThan(total())) {
            discount = total();
        }
    }

    /** 由领域服务算好优惠后交给订单，订单自己检查优惠是否合法 */
    public void applyDiscount(Money discount) {
        mustBe(OrderStatus.DRAFT, "只有草稿订单能使用优惠");
        if (discount.greaterThan(total())) {
            throw new DomainException("优惠 " + discount + " 不能超过商品总额 " + total());
        }
        this.discount = discount;
    }

    // ---------------------------------------------------------------- 状态变化

    public void place() {
        mustBe(OrderStatus.DRAFT, "订单已经提交过了");
        if (lines.isEmpty()) {
            throw new DomainException("订单里至少要有一件商品");
        }
        if (payable().greaterThan(MAX_PAYABLE)) {
            throw new DomainException("单笔订单不能超过 " + MAX_PAYABLE + "，请拆单");
        }
        status = OrderStatus.PLACED;
        events.add(new OrderPlaced(id, customerId, payable(), itemCount()));
    }

    public void pay(Money amount) {
        mustBe(OrderStatus.PLACED, "订单当前状态是「" + status.label + "」，不能支付");
        if (!amount.equals(payable())) {
            throw new DomainException("支付金额 " + amount + " 与应付金额 " + payable() + " 不一致");
        }
        status = OrderStatus.PAID;
        events.add(new OrderPaid(id, amount));
    }

    public void cancel(String reason) {
        if (status == OrderStatus.CANCELLED) {
            throw new DomainException("订单已经取消了");
        }
        boolean refund = status == OrderStatus.PAID;
        status = OrderStatus.CANCELLED;
        events.add(new OrderCancelled(id, reason, refund));
    }

    // ---------------------------------------------------------------- 查询

    public Money total() {
        return lines.values().stream().map(OrderLine::subtotal).reduce(Money.zero(), Money::plus);
    }

    public Money payable() {
        return total().minus(discount);
    }

    public int itemCount() {
        return lines.values().stream().mapToInt(OrderLine::quantity).sum();
    }

    /** 只读视图：外面能看到订单行，但改不了（List 不可修改，OrderLine 没有公开的修改方法） */
    public List<OrderLine> lines() {
        return List.copyOf(lines.values());
    }

    public OrderId id() {
        return id;
    }

    public CustomerId customerId() {
        return customerId;
    }

    public OrderStatus status() {
        return status;
    }

    public Money discount() {
        return discount;
    }

    /** 取出并清空待发布的事件。应用服务在保存成功后调用。 */
    public List<DomainEvent> pullEvents() {
        List<DomainEvent> out = Collections.unmodifiableList(new ArrayList<>(events));
        events.clear();
        return out;
    }

    private OrderLine line(ProductId productId) {
        OrderLine l = lines.get(productId);
        if (l == null) {
            throw new DomainException("订单里没有这个商品：" + productId.value());
        }
        return l;
    }

    private void mustBe(OrderStatus expected, String message) {
        if (status != expected) {
            throw new DomainException(message);
        }
    }
}
