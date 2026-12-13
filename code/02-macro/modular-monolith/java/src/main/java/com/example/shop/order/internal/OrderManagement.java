package com.example.shop.order.internal;

import com.example.shop.catalog.CatalogApi;
import com.example.shop.catalog.ProductView;
import com.example.shop.inventory.InventoryApi;
import com.example.shop.order.OrderPlaced;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.support.GeneratedKeyHolder;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.sql.PreparedStatement;
import java.sql.Statement;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * 下单流程。和 2.1 比，最大的区别有三个：
 *   1. 商品信息通过 CatalogApi 拿，不直接查 catalog_product 表；
 *   2. 扣库存通过 InventoryApi.reserve，不直接改 inventory_stock 表；
 *   3. 不再直接调用「发短信」，而是发布一个 OrderPlaced 事件，通知模块自己去处理。
 */
@Service
class OrderManagement {
    record Item(long productId, int quantity) {}

    record Line(long productId, String name, int price, int quantity) {}

    private final CatalogApi catalog;
    private final InventoryApi inventory;
    private final ApplicationEventPublisher events;
    private final JdbcTemplate jdbc;

    OrderManagement(CatalogApi catalog, InventoryApi inventory, ApplicationEventPublisher events, JdbcTemplate jdbc) {
        this.catalog = catalog;
        this.inventory = inventory;
        this.events = events;
        this.jdbc = jdbc;
    }

    @Transactional   // 同一个数据库，一个本地事务就能包住「扣库存 + 写订单 + 记录事件」
    public Map<String, Object> placeOrder(String userId, List<Item> items) {
        if (items == null || items.isEmpty()) throw new OrderException(400, "购物车是空的");
        List<Line> lines = new ArrayList<>();
        for (Item item : items) {
            if (item.quantity() <= 0) throw new OrderException(400, "数量必须大于 0");
            ProductView p = catalog.findProduct(item.productId())                 // 1. 走 catalog 的公开接口
                    .orElseThrow(() -> new OrderException(404, "商品不存在：" + item.productId()));
            inventory.reserve(p.id(), item.quantity());                           // 2. 走 inventory 的公开接口
            lines.add(new Line(p.id(), p.name(), p.price(), item.quantity()));
        }
        int amount = lines.stream().mapToInt(l -> l.price() * l.quantity()).sum();
        int discount = amount >= 300 ? 30 : 0;
        long orderId = insertOrder(userId, lines, amount, discount);
        // 3. 发布事件：事务提交以后，notification 模块的监听器才会异步收到它
        events.publishEvent(new OrderPlaced(orderId, userId, amount - discount));
        Map<String, Object> result = new LinkedHashMap<>();   // 用有序 Map，返回的 JSON 字段顺序固定
        result.put("id", orderId);
        result.put("userId", userId);
        result.put("lines", lines);
        result.put("amount", amount);
        result.put("discount", discount);
        result.put("total", amount - discount);
        result.put("status", "CREATED");
        return result;
    }

    private long insertOrder(String userId, List<Line> lines, int amount, int discount) {
        GeneratedKeyHolder key = new GeneratedKeyHolder();
        jdbc.update(con -> {
            PreparedStatement ps = con.prepareStatement(
                    "INSERT INTO orders_order (user_id, amount, discount, total, status) VALUES (?, ?, ?, ?, 'CREATED')",
                    Statement.RETURN_GENERATED_KEYS);
            ps.setString(1, userId);
            ps.setInt(2, amount);
            ps.setInt(3, discount);
            ps.setInt(4, amount - discount);
            return ps;
        }, key);
        long id = key.getKey().longValue();
        for (Line l : lines) {
            jdbc.update("INSERT INTO orders_line VALUES (?, ?, ?, ?, ?)", id, l.productId(), l.name(), l.price(),
                    l.quantity());
        }
        return id;
    }

    public Map<String, Object> getOrder(long id) {
        List<Map<String, Object>> rows = jdbc.queryForList(
                "SELECT id AS \"id\", user_id AS \"userId\", amount AS \"amount\", discount AS \"discount\", "
                        + "total AS \"total\", status AS \"status\" FROM orders_order WHERE id = ?", id);
        if (rows.isEmpty()) throw new OrderException(404, "订单不存在：" + id);
        return rows.get(0);
    }
}
