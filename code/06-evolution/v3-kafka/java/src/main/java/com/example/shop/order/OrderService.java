package com.example.shop.order;

import java.math.BigDecimal;
import java.sql.PreparedStatement;
import java.sql.Statement;
import java.sql.Timestamp;
import java.time.LocalDateTime;
import java.util.Optional;

import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.core.RowMapper;
import org.springframework.jdbc.support.GeneratedKeyHolder;
import org.springframework.stereotype.Service;
import org.springframework.transaction.support.TransactionTemplate;

import com.example.shop.catalog.Product;
import com.example.shop.catalog.ProductService;
import com.example.shop.common.ApiException;
import com.example.shop.inventory.InventoryService;
import com.example.shop.inventory.RedisStockService;

@Service
public class OrderService {
    private static final RowMapper<Order> MAPPER = (rs, i) -> new Order(
            rs.getLong("id"), rs.getLong("user_id"), rs.getLong("product_id"), rs.getInt("quantity"),
            rs.getBigDecimal("amount"), rs.getString("status"), rs.getString("trade_no"),
            rs.getTimestamp("created_at").toLocalDateTime(),
            rs.getTimestamp("paid_at") == null ? null : rs.getTimestamp("paid_at").toLocalDateTime());

    private final JdbcTemplate jdbc;
    private final ProductService products;
    private final InventoryService inventory;
    private final RedisStockService redisStock;
    private final TransactionTemplate tx;

    public OrderService(JdbcTemplate jdbc, ProductService products, InventoryService inventory,
                        RedisStockService redisStock, TransactionTemplate tx) {
        this.jdbc = jdbc;
        this.products = products;
        this.inventory = inventory;
        this.redisStock = redisStock;
        this.tx = tx;
    }

    /**
     * 下单。v2 在 v1 的事务前面加了一道「Redis 预扣」：
     *   1. Redis 里预扣库存（Lua 脚本，原子操作），扣不到直接返回「库存不足」，不碰数据库；
     *   2. 扣到了，再进数据库事务：真正扣库存（带条件的 UPDATE，双保险）+ 建订单；
     *   3. 数据库这一步失败了，把 Redis 里预扣的加回去（补偿）。
     * 注意事务只包住第 2 步。Redis 不参与数据库事务，所以需要第 3 步手动补偿。
     */
    public Order placeOrder(long userId, long productId, int quantity) {
        if (quantity < 1 || quantity > 5) {
            throw new ApiException(HttpStatus.BAD_REQUEST, "每单购买数量需要在 1 到 5 之间");
        }
        Product p = products.find(productId).orElseThrow(() -> new ApiException(HttpStatus.NOT_FOUND, "商品不存在"));
        if (!redisStock.tryDeduct(productId, quantity)) {
            throw new ApiException(HttpStatus.CONFLICT, "库存不足");
        }
        try {
            return tx.execute(status -> insertOrder(userId, p, quantity));
        } catch (RuntimeException e) {
            redisStock.release(productId, quantity);      // 补偿：数据库没扣成，Redis 也要还回去
            throw e;
        }
    }

    private Order insertOrder(long userId, Product p, int quantity) {
        if (!inventory.deduct(p.id(), quantity)) {         // 数据库仍然是最终的「账本」
            throw new ApiException(HttpStatus.CONFLICT, "库存不足");
        }
        BigDecimal amount = p.price().multiply(BigDecimal.valueOf(quantity));
        LocalDateTime now = LocalDateTime.now();
        GeneratedKeyHolder key = new GeneratedKeyHolder();
        jdbc.update(con -> {
            PreparedStatement ps = con.prepareStatement(
                    "INSERT INTO orders (user_id, product_id, quantity, amount, status, created_at) "
                            + "VALUES (?, ?, ?, ?, 'UNPAID', ?)", Statement.RETURN_GENERATED_KEYS);
            ps.setLong(1, userId);
            ps.setLong(2, p.id());
            ps.setInt(3, quantity);
            ps.setBigDecimal(4, amount);
            ps.setTimestamp(5, Timestamp.valueOf(now));
            return ps;
        }, key);
        return new Order(key.getKey().longValue(), userId, p.id(), quantity, amount, "UNPAID", null, now, null);
    }

    public Optional<Order> find(long id) {
        return jdbc.query("SELECT * FROM orders WHERE id = ?", MAPPER, id).stream().findFirst();
    }

    /**
     * 把订单从 UNPAID 改成 PAID。WHERE status = 'UNPAID' 是幂等的关键：
     * 同一个订单的支付回调来两次，第二次 UPDATE 影响 0 行，我们就知道「已经处理过了」。
     */
    public boolean markPaid(long id, String tradeNo) {
        return jdbc.update("UPDATE orders SET status = 'PAID', trade_no = ?, paid_at = ? "
                + "WHERE id = ? AND status = 'UNPAID'", tradeNo, Timestamp.valueOf(LocalDateTime.now()), id) == 1;
    }
}
