package com.example.shop.application;

import com.example.shop.application.port.in.PlaceOrderUseCase;
import com.example.shop.application.port.out.Notifier;
import com.example.shop.application.port.out.OrderRepository;
import com.example.shop.application.port.out.ProductRepository;
import com.example.shop.application.port.out.StockRepository;
import com.example.shop.application.port.out.Transactions;
import com.example.shop.domain.DomainException;
import com.example.shop.domain.Order;
import com.example.shop.domain.OrderLine;
import com.example.shop.domain.Product;

import java.util.ArrayList;
import java.util.List;

/**
 * 下单用例：编排业务流程。注意这个类：
 *   - 没有任何 Spring 注解（由 config 包负责 new 出来、装配端口）；
 *   - 只认识端口（接口），不知道背后是内存、H2 还是 MySQL，也不知道请求来自 HTTP 还是测试。
 * 所以它可以在毫秒级的单元测试里，用内存适配器跑完所有业务分支。
 */
public class PlaceOrderService implements PlaceOrderUseCase {
    private final ProductRepository products;
    private final StockRepository stock;
    private final OrderRepository orders;
    private final Notifier notifier;
    private final Transactions tx;

    public PlaceOrderService(ProductRepository products, StockRepository stock, OrderRepository orders,
                             Notifier notifier, Transactions tx) {
        this.products = products;
        this.stock = stock;
        this.orders = orders;
        this.notifier = notifier;
        this.tx = tx;
    }

    @Override
    public Order placeOrder(String userId, List<Item> items) {
        Order saved = tx.inTransaction(() -> {
            List<OrderLine> lines = new ArrayList<>();
            for (Item item : items == null ? List.<Item>of() : items) {
                if (item.quantity() <= 0) {
                    throw new DomainException(DomainException.Kind.INVALID, "数量必须大于 0");
                }
                Product p = products.findById(item.productId()).orElseThrow(() ->
                        new DomainException(DomainException.Kind.NOT_FOUND, "商品不存在：" + item.productId()));
                int left = stock.quantityOf(p.id());
                if (left < item.quantity()) {   // 够不够，是业务判断，放在核心里
                    throw new DomainException(DomainException.Kind.CONFLICT,
                            "库存不足：" + p.name() + " 只剩 " + left + " 件");
                }
                stock.save(p.id(), left - item.quantity());
                lines.add(new OrderLine(p.id(), p.name(), p.price(), item.quantity()));
            }
            return orders.save(Order.place(userId, lines));   // 满减规则在领域对象 Order 里
        });
        notifier.orderPlaced(saved);   // 事务提交以后再通知
        return saved;
    }
}
