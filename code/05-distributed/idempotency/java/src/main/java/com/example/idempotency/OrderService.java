package com.example.idempotency;

import com.example.idempotency.Dtos.OrderRequest;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.support.GeneratedKeyHolder;
import org.springframework.jdbc.support.KeyHolder;
import org.springframework.stereotype.Service;

import java.sql.PreparedStatement;
import java.sql.Statement;
import java.util.List;
import java.util.Map;
import java.util.Optional;

@Service
public class OrderService {

    private final JdbcTemplate jdbc;

    public OrderService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    /** 创建结果：订单号 + 是不是重复请求 */
    public record CreateResult(long orderId, boolean duplicate) {}

    // ---------------------------------------------------------------------------
    // 1. 幂等键 + 唯一索引
    // ---------------------------------------------------------------------------

    /** ❌ 反面教材：先查一下有没有，没有再插入。并发时两个请求都会「查到没有」，然后都插入 */
    public CreateResult createOrderNaive(String requestId, OrderRequest req) {
        List<Long> existing = jdbc.queryForList("SELECT id FROM orders_naive WHERE request_id = ?", Long.class, requestId);
        if (!existing.isEmpty()) {
            return new CreateResult(existing.get(0), true);
        }
        sleep(50);   // 模拟查完之后、插入之前的其他业务逻辑（校验库存、算价格……）
        long id = insert("INSERT INTO orders_naive(request_id, user_id, product_id, amount) VALUES (?, ?, ?, ?)",
                requestId, req);
        return new CreateResult(id, false);
    }

    /** ✅ 幂等键 + 唯一索引：直接插入，靠数据库的唯一索引拦住重复；重复时把第一次的结果原样返回 */
    public CreateResult createOrder(String requestId, OrderRequest req) {
        sleep(50);   // 和上面一样的「其他业务逻辑」，证明慢也不怕
        try {
            long id = insert("INSERT INTO orders(request_id, user_id, product_id, amount) VALUES (?, ?, ?, ?)",
                    requestId, req);
            return new CreateResult(id, false);
        } catch (DuplicateKeyException e) {   // 唯一索引冲突 = 这个幂等键已经处理过了
            Long id = jdbc.queryForObject("SELECT id FROM orders WHERE request_id = ?", Long.class, requestId);
            return new CreateResult(id, true);
        }
    }

    /** Token 机制里真正下单的部分：令牌已经保证了只会进来一次，这里不需要幂等键 */
    public long createOrderWithoutKey(OrderRequest req) {
        sleep(50);
        return insert("INSERT INTO orders(request_id, user_id, product_id, amount) VALUES (?, ?, ?, ?)", null, req);
    }

    public Map<String, Object> count() {
        return Map.of(
                "orders", jdbc.queryForObject("SELECT COUNT(*) FROM orders", Long.class),
                "naiveOrders", jdbc.queryForObject("SELECT COUNT(*) FROM orders_naive", Long.class));
    }

    // ---------------------------------------------------------------------------
    // 3. 状态机防重：UPDATE ... WHERE status = '旧状态'
    // ---------------------------------------------------------------------------

    /** 尝试把订单从 from 状态改成 to 状态。返回 true 表示「这一次」真的改成功了 */
    public boolean transit(long orderId, String from, String to) {
        // 关键：WHERE 里带上旧状态。并发的 5 个请求里，只有第一个能匹配到 status = 'CREATED'
        return jdbc.update("UPDATE orders SET status = ? WHERE id = ? AND status = ?", to, orderId, from) == 1;
    }

    public Optional<String> status(long orderId) {
        List<String> s = jdbc.queryForList("SELECT status FROM orders WHERE id = ?", String.class, orderId);
        return s.stream().findFirst();
    }

    private long insert(String sql, String requestId, OrderRequest req) {
        KeyHolder kh = new GeneratedKeyHolder();
        jdbc.update(con -> {
            PreparedStatement ps = con.prepareStatement(sql, Statement.RETURN_GENERATED_KEYS);
            ps.setString(1, requestId);
            ps.setLong(2, req.userId());
            ps.setLong(3, req.productId());
            ps.setDouble(4, req.amount());
            return ps;
        }, kh);
        return kh.getKey().longValue();
    }

    static void sleep(long ms) {
        try {
            Thread.sleep(ms);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }
}
