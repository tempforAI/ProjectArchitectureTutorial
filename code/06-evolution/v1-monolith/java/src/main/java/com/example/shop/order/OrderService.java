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
import org.springframework.transaction.annotation.Transactional;

import com.example.shop.catalog.Product;
import com.example.shop.catalog.ProductService;
import com.example.shop.common.ApiException;
import com.example.shop.inventory.InventoryService;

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

    public OrderService(JdbcTemplate jdbc, ProductService products, InventoryService inventory) {
        this.jdbc = jdbc;
        this.products = products;
        this.inventory = inventory;
    }

    /**
     * 下单 = 扣库存 + 生成一条「待支付」订单。
     * 两件事放在同一个数据库事务里（@Transactional）：要么都成功，要么都不发生。
     * 单体 + 单库最大的福利就是这个：一致性由数据库保证，一行注解搞定。
     * （v4 拆成微服务后，库存和订单在两个数据库里，这个福利就没了。）
     */
    @Transactional
    public Order placeOrder(long userId, long productId, int quantity) {
        if (quantity < 1 || quantity > 5) {
            throw new ApiException(HttpStatus.BAD_REQUEST, "每单购买数量需要在 1 到 5 之间");
        }
        Product p = products.find(productId).orElseThrow(() -> new ApiException(HttpStatus.NOT_FOUND, "商品不存在"));
        if (!inventory.deduct(productId, quantity)) {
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
            ps.setLong(2, productId);
            ps.setInt(3, quantity);
            ps.setBigDecimal(4, amount);
            ps.setTimestamp(5, Timestamp.valueOf(now));
            return ps;
        }, key);
        long id = key.getKey().longValue();
        return new Order(id, userId, productId, quantity, amount, "UNPAID", null, now, null);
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
