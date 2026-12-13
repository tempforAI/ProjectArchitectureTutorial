package com.example.inventory;

import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;

/**
 * 库存的业务逻辑。注意：这里的事务（@Transactional）只管得了库存服务自己的数据库。
 * 订单服务那边的数据库，库存服务既看不见，也管不着。这就是「每个服务一个数据库」的含义。
 */
@Service
public class InventoryService {

    private final JdbcClient jdbc;

    public InventoryService(JdbcClient jdbc) {
        this.jdbc = jdbc;
    }

    public List<Map<String, Object>> listStock() {
        return jdbc.sql("SELECT product_id, name, available, reserved FROM stock ORDER BY product_id")
                .query((rs, i) -> stockRow(rs.getLong(1), rs.getString(2), rs.getInt(3), rs.getInt(4)))
                .list();
    }

    public Map<String, Object> getStock(long productId) {
        return jdbc.sql("SELECT product_id, name, available, reserved FROM stock WHERE product_id = ?")
                .param(productId)
                .query((rs, i) -> stockRow(rs.getLong(1), rs.getString(2), rs.getInt(3), rs.getInt(4)))
                .optional()
                .orElseThrow(() -> new ApiException(HttpStatus.NOT_FOUND, "商品不存在"));
    }

    /**
     * 预留库存（下单时调用）。
     * 1. 同一个 orderRef 已经预留过，直接返回上次的结果：调用方超时重试时不会重复扣库存（幂等）。
     * 2. 用一条带条件的 UPDATE 扣库存：available >= 数量 才扣，数据库保证不会扣成负数。
     */
    @Transactional
    public Map<String, Object> reserve(String orderRef, long productId, int quantity) {
        if (quantity <= 0) {
            throw new ApiException(HttpStatus.BAD_REQUEST, "数量必须大于 0");
        }
        Optional<String> existing = jdbc.sql("SELECT status FROM reservation WHERE order_ref = ?")
                .param(orderRef).query(String.class).optional();
        if (existing.isPresent()) {
            Map<String, Object> again = new LinkedHashMap<>(getStock(productId));
            again.put("orderRef", orderRef);
            again.put("status", existing.get());
            again.put("idempotent", true);   // 告诉调用方：这是一次重复请求，没有再扣
            return again;
        }
        int updated = jdbc.sql("""
                        UPDATE stock SET available = available - :q, reserved = reserved + :q
                        WHERE product_id = :pid AND available >= :q""")
                .param("q", quantity).param("pid", productId)
                .update();
        if (updated == 0) {
            getStock(productId);   // 商品不存在时这里会抛 404
            throw new ApiException(HttpStatus.CONFLICT, "库存不足");
        }
        jdbc.sql("INSERT INTO reservation (order_ref, product_id, quantity, status) VALUES (?, ?, ?, 'RESERVED')")
                .params(orderRef, productId, quantity)
                .update();
        Map<String, Object> body = new LinkedHashMap<>(getStock(productId));
        body.put("orderRef", orderRef);
        body.put("status", "RESERVED");
        body.put("idempotent", false);
        return body;
    }

    /**
     * 释放库存（补偿操作）：订单创建失败或取消时，把预留的库存还回去。
     * 同样是幂等的：已经释放过就什么也不做。
     */
    @Transactional
    public Map<String, Object> release(String orderRef) {
        record Res(long productId, int quantity, String status) {}
        Res r = jdbc.sql("SELECT product_id, quantity, status FROM reservation WHERE order_ref = ? FOR UPDATE")
                .param(orderRef)
                .query((rs, i) -> new Res(rs.getLong(1), rs.getInt(2), rs.getString(3)))
                .optional()
                .orElseThrow(() -> new ApiException(HttpStatus.NOT_FOUND, "没有这个预留记录"));
        if ("RESERVED".equals(r.status())) {
            jdbc.sql("UPDATE stock SET available = available + ?, reserved = reserved - ? WHERE product_id = ?")
                    .params(r.quantity(), r.quantity(), r.productId())
                    .update();
            jdbc.sql("UPDATE reservation SET status = 'RELEASED' WHERE order_ref = ?").param(orderRef).update();
        }
        Map<String, Object> body = new LinkedHashMap<>(getStock(r.productId()));
        body.put("orderRef", orderRef);
        body.put("status", "RELEASED");
        return body;
    }

    /** 演示用：把库存恢复成初始数据，方便反复运行 scripts/demo.py */
    @Transactional
    public void resetDemoData() {
        jdbc.sql("DELETE FROM reservation").update();
        jdbc.sql("UPDATE stock SET available = CASE product_id WHEN 1 THEN 10 WHEN 2 THEN 5 ELSE 2 END, reserved = 0")
                .update();
    }

    private static Map<String, Object> stockRow(long id, String name, int available, int reserved) {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("productId", id);
        m.put("name", name);
        m.put("available", available);
        m.put("reserved", reserved);
        return m;
    }
}
