package com.example.order.application;

import com.example.order.domain.Customer;
import com.example.order.domain.CustomerRepository;
import com.example.order.domain.DomainException;
import com.example.order.domain.Ids.CustomerId;
import com.example.order.domain.Ids.OrderId;
import com.example.order.domain.Ids.ProductId;
import com.example.order.domain.Money;
import com.example.order.domain.Order;
import com.example.order.domain.OrderRepository;
import com.example.order.domain.PricingService;

import java.util.List;

/**
 * 应用服务（Application Service）：一个用例一个方法，负责「编排」，自己不写业务规则。
 *
 * 它做的事永远是这几步：
 *  1. 用仓储取出聚合；
 *  2. 调用聚合或领域服务的方法（业务规则在那里面）；
 *  3. 用仓储保存聚合；
 *  4. 发布聚合记下的领域事件。
 *
 * 事务边界也在这一层：在 Spring 项目里，这里的每个 public 方法上加 @Transactional，
 * 一个事务只修改一个聚合。
 */
public class OrderApplicationService {

    public record Item(String productId, String name, long unitPriceCents, int quantity) {
    }

    private final OrderRepository orders;
    private final CustomerRepository customers;
    private final PricingService pricing;
    private final EventPublisher publisher;

    public OrderApplicationService(OrderRepository orders, CustomerRepository customers, PricingService pricing,
                                   EventPublisher publisher) {
        this.orders = orders;
        this.customers = customers;
        this.pricing = pricing;
        this.publisher = publisher;
    }

    /** 用例：下单 */
    public OrderId placeOrder(String customerId, List<Item> items) {
        Customer customer = customers.findById(new CustomerId(customerId))
                .orElseThrow(() -> new DomainException("顾客不存在：" + customerId));
        Order order = Order.draft(customer.id());
        for (Item i : items) {
            order.addItem(new ProductId(i.productId()), i.name(), Money.cny(i.unitPriceCents()), i.quantity());
        }
        order.applyDiscount(pricing.memberDiscount(order, customer));   // 跨聚合的规则交给领域服务
        order.place();                                                    // 不变量由订单自己检查
        orders.save(order);
        publisher.publish(order.pullEvents());                            // 保存成功后才发布事件
        return order.id();
    }

    /** 用例：支付 */
    public void pay(String orderId, long amountCents) {
        Order order = load(orderId);
        order.pay(Money.cny(amountCents));
        orders.save(order);
        publisher.publish(order.pullEvents());
    }

    /** 用例：取消 */
    public void cancel(String orderId, String reason) {
        Order order = load(orderId);
        order.cancel(reason);
        orders.save(order);
        publisher.publish(order.pullEvents());
    }

    public Order load(String orderId) {
        return orders.findById(new OrderId(orderId)).orElseThrow(() -> new DomainException("订单不存在：" + orderId));
    }
}
