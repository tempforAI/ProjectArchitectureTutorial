package com.example.order;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Service;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;

/**
 * 下单流程。和单体相比，最大的不同是：「扣库存」和「保存订单」分别发生在两个服务、两个数据库里，
 * 没有一个数据库事务能把它们包在一起。所以要自己处理「一半成功、一半失败」的情况。
 */
@Service
public class OrderService {
    private static final Logger log = LoggerFactory.getLogger(OrderService.class);

    private final JdbcClient jdbc;
    private final InventoryClient inventory;

    public OrderService(JdbcClient jdbc, InventoryClient inventory) {
        this.jdbc = jdbc;
        this.inventory = inventory;
    }

    public Map<String, Object> placeOrder(String requestId, long userId, long productId, int quantity,
                                          boolean failAfterReserve) {
        String orderRef = "ORD-" + UUID.randomUUID().toString().substring(0, 8);

        // 第 1 步：远程调用库存服务预留库存。可能成功、被拒绝（库存不足）、或者超时出错
        Map<String, Object> reserved;
        try {
            reserved = inventory.reserve(requestId, orderRef, productId, quantity);
        } catch (InventoryClient.Rejected | InventoryClient.Unavailable e) {
            log.warn("[{}] 预留库存失败：{}", requestId, e.getMessage());
            // 降级：库存服务不可用时，给用户一个清楚的提示，而不是让请求一直挂着
            throw new ApiException(InventoryClient.statusOf(e), e.getMessage());
        }

        // 第 2 步：在订单服务自己的数据库里保存订单
        try {
            if (failAfterReserve) {
                // 演示用：模拟「库存已经扣了，但保存订单时数据库出错」
                throw new IllegalStateException("模拟：保存订单时数据库出错");
            }
            long id = jdbc.sql("""
                            INSERT INTO orders (order_ref, user_id, product_id, product_name, quantity, status)
                            VALUES (?, ?, ?, ?, ?, 'CREATED') RETURNING id""")
                    .params(orderRef, userId, productId, reserved.get("name"), quantity)
                    .query(Long.class).single();
            log.info("[{}] 订单 {} 创建成功", requestId, orderRef);
            return getOrder(id);
        } catch (RuntimeException e) {
            // 第 3 步（补偿）：订单没存成，必须把刚才预留的库存还回去，否则库存就「凭空少了」
            log.error("[{}] 保存订单失败，开始补偿：释放库存 {}", requestId, orderRef);
            try {
                inventory.release(requestId, orderRef);
            } catch (RuntimeException releaseError) {
                // 补偿也失败了：只能记下来，交给定时对账任务或人工处理。分布式事务的难点就在这里（第 5 章详细讲）
                log.error("[{}] 补偿失败，需要对账：{}", requestId, releaseError.getMessage());
            }
            throw new ApiException(HttpStatus.INTERNAL_SERVER_ERROR, "下单失败，已释放预留的库存：" + e.getMessage());
        }
    }

    public Map<String, Object> getOrder(long id) {
        return jdbc.sql("SELECT * FROM orders WHERE id = ?").param(id)
                .query((rs, i) -> row(rs))
                .optional()
                .orElseThrow(() -> new ApiException(HttpStatus.NOT_FOUND, "订单不存在"));
    }

    public List<Map<String, Object>> listOrders() {
        return jdbc.sql("SELECT * FROM orders ORDER BY id DESC LIMIT 20").query((rs, i) -> row(rs)).list();
    }

    private static Map<String, Object> row(java.sql.ResultSet rs) throws java.sql.SQLException {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("id", rs.getLong("id"));
        m.put("orderRef", rs.getString("order_ref"));
        m.put("userId", rs.getLong("user_id"));
        m.put("productId", rs.getLong("product_id"));
        m.put("productName", rs.getString("product_name"));
        m.put("quantity", rs.getInt("quantity"));
        m.put("status", rs.getString("status"));
        return m;
    }
}
