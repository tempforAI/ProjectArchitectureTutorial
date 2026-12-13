package com.example.shop.adapter.out.jdbc;

import com.example.shop.application.port.out.OrderRepository;
import com.example.shop.domain.Order;
import com.example.shop.domain.OrderLine;
import org.springframework.jdbc.support.GeneratedKeyHolder;

import java.sql.PreparedStatement;
import java.sql.Statement;
import java.util.List;
import java.util.Optional;

/** 出站适配器：订单表 + 订单行表。领域对象和表结构之间的转换，全在这里 */
public class JdbcOrderRepository implements OrderRepository {
    private final JdbcDatabase db;

    public JdbcOrderRepository(JdbcDatabase db) {
        this.db = db;
    }

    @Override
    public Order save(Order order) {
        GeneratedKeyHolder key = new GeneratedKeyHolder();
        db.jdbc.update(con -> {
            PreparedStatement ps = con.prepareStatement("INSERT INTO orders (user_id, amount, discount, total, status)"
                    + " VALUES (?, ?, ?, ?, ?)", Statement.RETURN_GENERATED_KEYS);
            ps.setString(1, order.userId());
            ps.setInt(2, order.amount());
            ps.setInt(3, order.discount());
            ps.setInt(4, order.total());
            ps.setString(5, order.status());
            return ps;
        }, key);
        long id = key.getKey().longValue();
        for (OrderLine l : order.lines()) {
            db.jdbc.update("INSERT INTO order_line VALUES (?, ?, ?, ?, ?)", id, l.productId(), l.name(), l.price(),
                    l.quantity());
        }
        return order.withId(id);
    }

    @Override
    public Optional<Order> findById(long id) {
        List<OrderLine> lines = db.jdbc.query(
                "SELECT product_id, name, price, quantity FROM order_line WHERE order_id = ?",
                (rs, i) -> new OrderLine(rs.getLong(1), rs.getString(2), rs.getInt(3), rs.getInt(4)), id);
        return db.jdbc.query("SELECT * FROM orders WHERE id = ?", (rs, i) -> new Order(rs.getLong("id"),
                rs.getString("user_id"), lines, rs.getInt("amount"), rs.getInt("discount"), rs.getInt("total"),
                rs.getString("status")), id).stream().findFirst();
    }
}
