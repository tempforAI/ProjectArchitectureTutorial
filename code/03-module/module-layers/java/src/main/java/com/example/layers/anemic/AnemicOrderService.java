package com.example.layers.anemic;

import com.example.layers.domain.DomainException;
import com.example.layers.web.dto.OrderResponse;
import com.example.layers.web.dto.PlaceOrderRequest;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.jdbc.support.GeneratedKeyHolder;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.Map;

/**
 * 贫血写法：同一个需求，所有东西都在这一个方法里。
 *
 * 它能跑，结果也和充血版一样（测试会证明）。问题在于：
 *   - 收的是 web 层的 PlaceOrderRequest、返回 OrderResponse：Service 被 HTTP 绑住了，
 *     消息队列想复用下单逻辑，得先伪造一个请求体
 *   - 规则（合并、99、20 行、5 万）、SQL、金额计算搅在一起，改一条规则要读完整个方法
 *   - 将来「后台补单」「批量导入」再写一个 Service 时，规则很容易漏抄一条
 * 业务简单时这样写完全没问题，见正文 3.6.6 什么时候贫血就够了。
 */
@Service
public class AnemicOrderService {
    private final JdbcClient jdbc;

    public AnemicOrderService(JdbcClient jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public OrderResponse placeOrder(PlaceOrderRequest request) {
        AnemicOrder order = new AnemicOrder();
        for (PlaceOrderRequest.Item item : request.items()) {
            Map<String, Object> row = jdbc.sql("SELECT name, price_cents FROM product WHERE sku = ?")
                    .param(item.sku()).query().listOfRows().stream().findFirst()
                    .orElseThrow(() -> new DomainException("PRODUCT_NOT_FOUND", "商品 " + item.sku() + " 不存在"));
            AnemicOrderLine existing = order.getLines().stream()
                    .filter(l -> l.getSku().equals(item.sku())).findFirst().orElse(null);
            if (existing != null) {
                int merged = existing.getQuantity() + item.quantity();
                if (merged > 99) {
                    throw new DomainException("LINE_QUANTITY_LIMIT",
                            item.sku() + " 合并后数量 " + merged + " 超过单行上限 99");
                }
                existing.setQuantity(merged);
            } else {
                if (order.getLines().size() >= 20) {
                    throw new DomainException("TOO_MANY_LINES", "一张订单最多 20 种商品");
                }
                AnemicOrderLine line = new AnemicOrderLine();
                line.setSku(item.sku());
                line.setName((String) row.get("NAME"));
                line.setUnitPriceCents(((Number) row.get("PRICE_CENTS")).longValue());
                line.setQuantity(item.quantity());
                order.getLines().add(line);
            }
            long total = 0;
            for (AnemicOrderLine l : order.getLines()) {
                total += l.getUnitPriceCents() * l.getQuantity();
            }
            if (total > 5_000_000L) {
                throw new DomainException("TOTAL_LIMIT", "单笔订单不能超过 5 万元，请拆单");
            }
            order.setTotalCents(total);
        }
        order.setStatus("PLACED");
        for (AnemicOrderLine l : order.getLines()) {
            int updated = jdbc.sql("UPDATE product SET stock = stock - ? WHERE sku = ? AND stock >= ?")
                    .param(l.getQuantity()).param(l.getSku()).param(l.getQuantity()).update();
            if (updated != 1) {
                throw new DomainException("INSUFFICIENT_STOCK", l.getName() + " 库存不足");
            }
        }
        var key = new GeneratedKeyHolder();
        jdbc.sql("INSERT INTO orders (status, total_cents, source) VALUES (?, ?, 'anemic')")
                .param(order.getStatus()).param(order.getTotalCents()).update(key, "id");
        order.setId(key.getKey().longValue());
        for (AnemicOrderLine l : order.getLines()) {
            jdbc.sql("INSERT INTO order_line (order_id, sku, name, unit_price_cents, quantity) VALUES (?, ?, ?, ?, ?)")
                    .param(order.getId()).param(l.getSku()).param(l.getName())
                    .param(l.getUnitPriceCents()).param(l.getQuantity()).update();
        }
        return new OrderResponse(order.getId(), order.getStatus(), order.getTotalCents(),
                OrderResponse.yuan(order.getTotalCents()),
                order.getLines().stream()
                        .map(l -> new OrderResponse.Line(l.getSku(), l.getName(), l.getQuantity(),
                                l.getUnitPriceCents() * l.getQuantity()))
                        .toList());
    }
}
