package com.example.inventory;

import java.sql.Timestamp;
import java.time.LocalDateTime;
import java.util.List;

import org.springframework.dao.DuplicateKeyException;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.support.TransactionTemplate;

/**
 * 拆成服务以后，扣库存从「同一个事务里的一条 UPDATE」变成了「一次网络调用」。
 * 网络调用会超时、会重试，所以扣减和释放都必须幂等，靠的是 inventory_log 表（以订单号为主键）。
 */
@Service
public class InventoryService {
    private final JdbcTemplate jdbc;
    private final TransactionTemplate tx;

    public InventoryService(JdbcTemplate jdbc, TransactionTemplate tx) {
        this.jdbc = jdbc;
        this.tx = tx;
    }

    public Integer stockOf(long productId) {
        List<Integer> rows = jdbc.queryForList("SELECT stock FROM inventory WHERE product_id = ?", Integer.class, productId);
        return rows.isEmpty() ? null : rows.get(0);
    }

    private String statusOf(long orderId) {
        List<String> rows = jdbc.queryForList("SELECT status FROM inventory_log WHERE order_id = ?", String.class, orderId);
        return rows.isEmpty() ? null : rows.get(0);
    }

    /**
     * 为某个订单扣库存。返回 "DEDUCTED"（这次扣了）或 "ALREADY_DEDUCTED"（之前扣过，重复请求）。
     * 库存不足、或者这个订单已经被取消，抛 409。
     */
    public String deduct(long orderId, long productId, int quantity) {
        try {
            return tx.execute(s -> {
                String st = statusOf(orderId);
                if ("DEDUCTED".equals(st)) {
                    return "ALREADY_DEDUCTED";
                }
                if ("RELEASED".equals(st)) {
                    // 「取消」比「扣减」先到（比如扣减请求在网络里堵了很久）：不能再扣，否则这份库存永远还不回来
                    throw new ApiException(HttpStatus.CONFLICT, "订单已取消，不能再扣库存");
                }
                // 先插流水：订单号是主键，两个相同的请求同时到，只有一个能插进去
                jdbc.update("INSERT INTO inventory_log (order_id, product_id, quantity, status, updated_at) "
                        + "VALUES (?, ?, ?, 'DEDUCTED', ?)", orderId, productId, quantity, now());
                // 还是 v1 那条带条件的 UPDATE，防超卖
                int rows = jdbc.update("UPDATE inventory SET stock = stock - ? WHERE product_id = ? AND stock >= ?",
                        quantity, productId, quantity);
                if (rows == 0) {
                    s.setRollbackOnly();        // 流水也一起回滚
                    throw new ApiException(HttpStatus.CONFLICT, "库存不足");
                }
                return "DEDUCTED";
            });
        } catch (DuplicateKeyException e) {
            return "ALREADY_DEDUCTED";          // 并发的重复请求，另一个已经扣了
        }
    }

    /**
     * 订单失败时的补偿：把扣掉的库存还回去。返回：
     *   RELEASED 这次还了；ALREADY_RELEASED 之前还过；NOTHING_TO_RELEASE 根本没扣过（只留一条占位记录）
     */
    public String release(long orderId, long productId, int quantity) {
        try {
            return tx.execute(s -> {
                String st = statusOf(orderId);
                if (st == null) {
                    // 「空回滚」：扣减请求可能还在路上。留一条 RELEASED 占位，之后它再到就会被拒绝
                    jdbc.update("INSERT INTO inventory_log (order_id, product_id, quantity, status, updated_at) "
                            + "VALUES (?, ?, ?, 'RELEASED', ?)", orderId, productId, quantity, now());
                    return "NOTHING_TO_RELEASE";
                }
                if ("RELEASED".equals(st)) {
                    return "ALREADY_RELEASED";
                }
                int changed = jdbc.update("UPDATE inventory_log SET status = 'RELEASED', updated_at = ? "
                        + "WHERE order_id = ? AND status = 'DEDUCTED'", now(), orderId);
                if (changed == 1) {
                    jdbc.update("UPDATE inventory SET stock = stock + "
                            + "(SELECT quantity FROM inventory_log WHERE order_id = ?) WHERE product_id = ?",
                            orderId, productId);
                }
                return "RELEASED";
            });
        } catch (DuplicateKeyException e) {
            return "ALREADY_RELEASED";
        }
    }

    private static Timestamp now() {
        return Timestamp.valueOf(LocalDateTime.now());
    }
}
