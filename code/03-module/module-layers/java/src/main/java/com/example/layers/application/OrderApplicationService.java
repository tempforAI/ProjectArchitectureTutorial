package com.example.layers.application;

import com.example.layers.domain.DomainException;
import com.example.layers.domain.Order;
import com.example.layers.domain.OrderRepository;
import com.example.layers.domain.Product;
import com.example.layers.domain.ProductRepository;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * 应用服务：一个 public 方法对应一个用例，负责「编排」，不负责「规则」。
 *
 * 它做的事情读起来像一份清单：
 *   开事务 → 查商品 → 让 Order 自己加行 → 扣库存 → 提交订单 → 保存
 * 真正的规则（数量上限、金额上限、合并同款）全在 Order 里。
 *
 * 事务边界放在这一层，因为「一次用例」正好是「一次要么全成要么全不成的操作」。
 * 放到 Controller 太宽（会把 HTTP 序列化也包进去），放到 Repository 太窄（每条 SQL 各提交各的）。
 */
@Service
public class OrderApplicationService {
    private final OrderRepository orders;
    private final ProductRepository products;

    public OrderApplicationService(OrderRepository orders, ProductRepository products) {
        this.orders = orders;
        this.products = products;
    }

    @Transactional
    public Order placeOrder(PlaceOrderCommand command) {
        Order order = Order.draft();
        for (PlaceOrderCommand.Item item : command.items()) {
            Product product = products.findBySku(item.sku())
                    .orElseThrow(() -> new DomainException("PRODUCT_NOT_FOUND", "商品 " + item.sku() + " 不存在"));
            order.addLine(product, item.quantity());
        }
        order.place();
        // 先让领域对象把规则全检查完，再动库存：规则不过就不碰数据库，省一次回滚
        for (var line : order.lines()) {
            if (!products.deductStock(line.sku(), line.quantity())) {
                // 抛出运行时异常，Spring 会回滚前面已经扣掉的库存
                throw new DomainException("INSUFFICIENT_STOCK", line.name() + " 库存不足");
            }
        }
        orders.save(order);
        return order;
    }

    @Transactional(readOnly = true)
    public Order getOrder(long id) {
        return orders.findById(id).orElseThrow(() -> new OrderNotFoundException(id));
    }
}
