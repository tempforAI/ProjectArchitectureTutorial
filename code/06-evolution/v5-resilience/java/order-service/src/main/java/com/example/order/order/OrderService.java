package com.example.order.order;

import java.math.BigDecimal;
import java.sql.PreparedStatement;
import java.sql.Statement;
import java.sql.Timestamp;
import java.time.LocalDateTime;
import java.util.Optional;
import java.util.concurrent.atomic.AtomicBoolean;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.core.RowMapper;
import org.springframework.jdbc.support.GeneratedKeyHolder;
import org.springframework.stereotype.Service;

import com.example.order.client.BreakerOpenException;
import com.example.order.client.InventoryClient;
import com.example.order.client.ProductClient;
import com.example.order.client.RemoteCallException;
import com.example.order.common.ApiException;

@Service
public class OrderService {
    private static final Logger log = LoggerFactory.getLogger(OrderService.class);
    private static final RowMapper<Order> MAPPER = (rs, i) -> new Order(
            rs.getLong("id"), rs.getLong("user_id"), rs.getLong("product_id"), rs.getInt("quantity"),
            rs.getBigDecimal("amount"), rs.getString("status"), rs.getString("trade_no"),
            rs.getTimestamp("created_at").toLocalDateTime(),
            rs.getTimestamp("paid_at") == null ? null : rs.getTimestamp("paid_at").toLocalDateTime());

    private final JdbcTemplate jdbc;
    private final ProductClient products;
    private final InventoryClient inventory;
    private final AtomicBoolean failAfterDeduct = new AtomicBoolean(false);   // 演示用：扣完库存后故意出错

    public OrderService(JdbcTemplate jdbc, ProductClient products, InventoryClient inventory) {
        this.jdbc = jdbc;
        this.products = products;
        this.inventory = inventory;
    }

    /**
     * 下单。v1 到 v3 是一个数据库事务：扣库存 + 建订单，要么都成功要么都回滚。
     * 拆服务以后，库存在另一个服务的另一个库里，一个事务包不住了。我们用最朴素的 Saga（编排式）：
     *   1. 本地建单，状态 PENDING；
     *   2. 调库存服务扣减（以订单号幂等）；
     *   3a. 成功：订单改成 UNPAID（待支付）；
     *   3b. 库存不足：订单改成 CANCELLED；
     *   3c. 出错或超时：不知道到底扣没扣，调「释放」补偿（也是幂等的），订单改成 CANCELLED。
     */
    public Order placeOrder(long userId, long productId, int quantity) {
        if (quantity < 1 || quantity > 5) {
            throw new ApiException(HttpStatus.BAD_REQUEST, "每单购买数量需要在 1 到 5 之间");
        }
        ProductClient.ProductInfo p;
        try {
            p = products.get(productId);
        } catch (RemoteCallException e) {
            throw new ApiException(HttpStatus.SERVICE_UNAVAILABLE, e.getMessage());
        }
        BigDecimal amount = p.price().multiply(BigDecimal.valueOf(quantity));
        long orderId = insertPending(userId, p, quantity, amount);                  // 第 1 步

        try {
            inventory.deduct(orderId, productId, quantity);                         // 第 2 步
        } catch (BreakerOpenException e) {                                          // v5：熔断，请求没发出去
            cancel(orderId, e.getMessage());                                        // 对方什么都没做，不用补偿
            throw new ApiException(HttpStatus.SERVICE_UNAVAILABLE, e.getMessage() + "，订单已取消，请稍后再试");
        } catch (ApiException e) {                                                  // 3b 库存不足
            cancel(orderId, e.getMessage());
            throw e;
        } catch (RemoteCallException e) {                                           // 3c 出错
            String r = inventory.release(orderId, productId, quantity);
            cancel(orderId, e.getMessage());
            log.warn("订单 {} 扣库存出错，已补偿：{}", orderId, r);
            throw new ApiException(HttpStatus.SERVICE_UNAVAILABLE, e.getMessage() + "，订单已取消");
        }

        if (failAfterDeduct.get()) {
            // 模拟「库存扣了，订单服务自己却出错了」（比如这时候数据库抖了一下）。必须把库存还回去
            String r = inventory.release(orderId, productId, quantity);
            cancel(orderId, "订单服务内部错误");
            throw new ApiException(HttpStatus.INTERNAL_SERVER_ERROR,
                    "模拟故障：扣完库存后订单服务出错，已调用库存服务补偿（" + r + "），订单已取消");
        }

        jdbc.update("UPDATE orders SET status = 'UNPAID' WHERE id = ? AND status = 'PENDING'", orderId); // 3a
        return find(orderId).orElseThrow();
    }

    public long insertPending(long userId, ProductClient.ProductInfo p, int quantity, BigDecimal amount) {
        GeneratedKeyHolder key = new GeneratedKeyHolder();
        jdbc.update(con -> {
            PreparedStatement ps = con.prepareStatement("INSERT INTO orders (user_id, product_id, product_name, "
                    + "quantity, amount, status, created_at) VALUES (?, ?, ?, ?, ?, 'PENDING', ?)",
                    Statement.RETURN_GENERATED_KEYS);
            ps.setLong(1, userId);
            ps.setLong(2, p.id());
            ps.setString(3, p.name());
            ps.setInt(4, quantity);
            ps.setBigDecimal(5, amount);
            ps.setTimestamp(6, Timestamp.valueOf(LocalDateTime.now()));
            return ps;
        }, key);
        return key.getKey().longValue();
    }

    public void cancel(long orderId, String reason) {
        jdbc.update("UPDATE orders SET status = 'CANCELLED', cancel_reason = ? WHERE id = ? AND status = 'PENDING'",
                reason, orderId);
    }

    public Optional<Order> find(long id) {
        return jdbc.query("SELECT * FROM orders WHERE id = ?", MAPPER, id).stream().findFirst();
    }

    public String cancelReasonOf(long id) {
        return jdbc.query("SELECT cancel_reason FROM orders WHERE id = ?", rs -> rs.next() ? rs.getString(1) : null, id);
    }

    /** UNPAID → PAID，幂等，和 v1 一样 */
    public boolean markPaid(long id, String tradeNo) {
        return jdbc.update("UPDATE orders SET status = 'PAID', trade_no = ?, paid_at = ? "
                + "WHERE id = ? AND status = 'UNPAID'", tradeNo, Timestamp.valueOf(LocalDateTime.now()), id) == 1;
    }

    public void markUnpaid(long orderId) {
        jdbc.update("UPDATE orders SET status = 'UNPAID' WHERE id = ? AND status = 'PENDING'", orderId);
    }

    public void setFailAfterDeduct(boolean on) {
        failAfterDeduct.set(on);
    }
}
