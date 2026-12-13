package com.example.layered.service;

import com.example.layered.domain.BusinessException;
import com.example.layered.domain.Order;
import com.example.layered.domain.OrderLine;
import com.example.layered.domain.Product;
import com.example.layered.repository.OrderRepository;
import com.example.layered.repository.ProductRepository;
import com.example.layered.repository.StockRepository;
import com.example.layered.repository.TransactionRunner;
import org.springframework.stereotype.Service;

import java.util.ArrayList;
import java.util.List;

import static com.example.layered.domain.BusinessException.Kind.*;

/**
 * 业务层：下单的所有规则都在这里，而且只在这里。
 * 它不知道 HTTP（没有 @RequestBody、没有状态码），也不知道数据存在哪（只调用 repository 的方法）。
 * 所以同一个 placeOrder，既可以被 Controller 调用，也可以被定时任务、消息消费者、单元测试调用。
 */
@Service
public class OrderService {

    /** 业务层的入参：一个简单的「下单命令」，和 HTTP 的请求体是两个东西 */
    public record Item(long productId, int quantity) {}

    static final int DISCOUNT_THRESHOLD = 300;
    static final int DISCOUNT_AMOUNT = 30;

    private final ProductRepository products;
    private final StockRepository stock;
    private final OrderRepository orders;
    private final TransactionRunner tx;
    private final NotificationService notifications;

    public OrderService(ProductRepository products, StockRepository stock, OrderRepository orders,
                        TransactionRunner tx, NotificationService notifications) {
        this.products = products;
        this.stock = stock;
        this.orders = orders;
        this.tx = tx;
        this.notifications = notifications;
    }

    public Order placeOrder(String userId, List<Item> items) {
        System.out.println("  [service] 开始下单，用户 " + userId);
        if (items == null || items.isEmpty()) throw new BusinessException(INVALID, "购物车是空的");
        return tx.inTransaction(() -> {
            List<OrderLine> lines = new ArrayList<>();
            for (Item item : items) {
                if (item.quantity() <= 0) throw new BusinessException(INVALID, "数量必须大于 0");
                Product p = products.findById(item.productId())
                        .orElseThrow(() -> new BusinessException(NOT_FOUND, "商品不存在：" + item.productId()));
                int left = stock.findQuantity(p.id());
                if (left < item.quantity()) {
                    throw new BusinessException(CONFLICT, "库存不足：" + p.name() + " 只剩 " + left + " 件");
                }
                stock.updateQuantity(p.id(), left - item.quantity());
                lines.add(new OrderLine(p.id(), p.name(), p.price(), item.quantity()));
            }
            int amount = lines.stream().mapToInt(OrderLine::subtotal).sum();
            int discount = calcDiscount(amount);
            Order order = orders.insert(userId, lines, amount, discount);
            notifications.sendSms(userId, "您的订单 " + order.id() + " 已创建，应付 " + order.total() + " 元");
            return order;
        });
    }

    /** 满 300 减 30。单独抽出来，方便单元测试，也方便以后改成策略模式（第 3 章） */
    static int calcDiscount(int amount) {
        return amount >= DISCOUNT_THRESHOLD ? DISCOUNT_AMOUNT : 0;
    }

    public Order getOrder(long id) {
        return orders.findById(id).orElseThrow(() -> new BusinessException(NOT_FOUND, "订单不存在：" + id));
    }
}
