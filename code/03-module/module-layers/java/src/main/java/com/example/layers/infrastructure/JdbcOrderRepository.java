package com.example.layers.infrastructure;

import com.example.layers.domain.Order;
import com.example.layers.domain.OrderLine;
import com.example.layers.domain.OrderRepository;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.jdbc.support.GeneratedKeyHolder;
import org.springframework.jdbc.support.KeyHolder;
import org.springframework.stereotype.Repository;

import java.util.List;
import java.util.Optional;

/**
 * 仓储只管「对象和表之间怎么转换」，不做任何业务判断。
 * 它也不开事务：调用它的应用服务已经开好了，这里的几条 INSERT 自动加入同一个事务。
 */
@Repository
public class JdbcOrderRepository implements OrderRepository {
    private final JdbcClient jdbc;

    public JdbcOrderRepository(JdbcClient jdbc) {
        this.jdbc = jdbc;
    }

    @Override
    public void save(Order order) {
        KeyHolder key = new GeneratedKeyHolder();
        jdbc.sql("INSERT INTO orders (status, total_cents, source) VALUES (?, ?, 'rich')")
                .param(order.status().name())
                .param(order.totalCents())
                .update(key, "id");
        long id = key.getKey().longValue();
        order.assignId(id);
        for (OrderLine line : order.lines()) {
            jdbc.sql("INSERT INTO order_line (order_id, sku, name, unit_price_cents, quantity) VALUES (?, ?, ?, ?, ?)")
                    .param(id).param(line.sku()).param(line.name()).param(line.unitPriceCents()).param(line.quantity())
                    .update();
        }
    }

    @Override
    public Optional<Order> findById(long id) {
        Optional<String> status = jdbc.sql("SELECT status FROM orders WHERE id = ?")
                .param(id).query(String.class).optional();
        if (status.isEmpty()) {
            return Optional.empty();
        }
        List<OrderLine> lines = jdbc.sql(
                        "SELECT sku, name, unit_price_cents, quantity FROM order_line WHERE order_id = ? ORDER BY sku")
                .param(id)
                .query((rs, n) -> new OrderLine(rs.getString("sku"), rs.getString("name"),
                        rs.getLong("unit_price_cents"), rs.getInt("quantity")))
                .list();
        return Optional.of(Order.restore(id, Order.Status.valueOf(status.get()), lines));
    }
}
