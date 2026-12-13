package com.example.monolith;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.util.*;

/**
 * 单体的「小饭馆厨房」：一个类里把整个下单流程做完。
 *
 * 下单 = 校验商品 → 检查并扣减库存 → 计算金额（满 300 减 30）→ 保存订单 → 发短信通知。
 * 这些步骤全是普通的方法调用，在同一个进程、同一个事务里完成：
 *   好处：简单、快、要么全成功要么全回滚，排查问题只看一个日志。
 *   代价：短信功能出故障，会把下单一起拖垮；报表慢，会把下单一起拖慢（见下面两个 admin/report 接口）。
 *
 * 注意：真实的单体不必把代码都写在一个类里（2.2、2.3 节会把它分层、分模块），
 * 「单体」说的是部署方式：一个进程、一个部署包、一个数据库。这里故意写在一起，让你一眼看完整个流程。
 */
@RestController
public class ShopController {

    private final Database db;
    /** 演示开关：模拟短信服务商故障 */
    private volatile boolean smsBroken = false;

    public ShopController(Database db) {
        this.db = db;
    }

    public record ItemRequest(long productId, int quantity) {}

    public record PlaceOrderRequest(String userId, List<ItemRequest> items) {}

    // ---------------- 商品 ----------------

    @GetMapping("/products")
    public List<Map<String, Object>> products() {
        List<Map<String, Object>> list = new ArrayList<>();
        for (Database.Product p : db.products.values()) {
            list.add(Map.of("id", p.id(), "name", p.name(), "price", p.price(), "stock", db.stock.get(p.id())));
        }
        return list;
    }

    // ---------------- 下单：整个流程都在这里 ----------------

    @PostMapping("/orders")
    public Database.Order placeOrder(@RequestBody PlaceOrderRequest req) {
        if (req.items() == null || req.items().isEmpty()) {
            throw new ApiException(HttpStatus.BAD_REQUEST, "购物车是空的");
        }
        long start = System.currentTimeMillis();
        Database.Order order = db.inTransaction(() -> {
            List<Database.OrderLine> lines = new ArrayList<>();
            int amount = 0;
            for (ItemRequest item : req.items()) {
                // 1. 校验商品（直接读商品表）
                Database.Product p = db.products.get(item.productId());
                if (p == null) throw new ApiException(HttpStatus.NOT_FOUND, "商品不存在：" + item.productId());
                if (item.quantity() <= 0) throw new ApiException(HttpStatus.BAD_REQUEST, "数量必须大于 0");
                // 2. 检查并扣减库存（直接改库存表）
                int left = db.stock.get(p.id());
                if (left < item.quantity()) {
                    throw new ApiException(HttpStatus.CONFLICT, "库存不足：" + p.name() + " 只剩 " + left + " 件");
                }
                db.stock.put(p.id(), left - item.quantity());
                lines.add(new Database.OrderLine(p.id(), p.name(), p.price(), item.quantity()));
                amount += p.price() * item.quantity();
            }
            // 3. 计算金额：满 300 减 30
            int discount = amount >= 300 ? 30 : 0;
            // 4. 保存订单（直接写订单表）
            long id = db.orderSeq.incrementAndGet();
            Database.Order o = new Database.Order(id, req.userId(), lines, amount, discount, amount - discount, "CREATED");
            db.orders.put(id, o);
            // 5. 发短信通知：也是一个普通的方法调用，失败了整个事务回滚
            sendSms(req.userId(), "您的订单 " + id + " 已创建，应付 " + o.total() + " 元");
            return o;
        });
        System.out.printf("[下单] 订单 %d 完成，耗时 %d ms%n", order.id(), System.currentTimeMillis() - start);
        return order;
    }

    private void sendSms(String userId, String text) {
        if (smsBroken) {
            // 短信服务商挂了：异常一路抛上去，库存扣减和订单都会被回滚
            throw new ApiException(HttpStatus.SERVICE_UNAVAILABLE, "短信服务不可用，下单失败（整个事务已回滚）");
        }
        db.notifications.add("给 " + userId + " 发短信：" + text);
    }

    @GetMapping("/orders/{id}")
    public Database.Order getOrder(@PathVariable long id) {
        Database.Order o = db.orders.get(id);
        if (o == null) throw new ApiException(HttpStatus.NOT_FOUND, "订单不存在：" + id);
        return o;
    }

    @GetMapping("/notifications")
    public List<String> notifications() {
        return db.notifications;
    }

    // ---------------- 报表：和下单共用同一个数据库 ----------------

    /**
     * 销售报表。模拟一条很重的统计 SQL：执行期间一直占着数据库锁（seconds 秒）。
     * 它在单体里和下单共用一个数据库、一个进程，所以它慢的时候，下单也只能排队等。
     */
    @GetMapping("/reports/sales")
    public Map<String, Object> salesReport(@RequestParam(defaultValue = "2") double seconds) {
        long start = System.currentTimeMillis();
        return db.inTransaction(() -> {
            sleep((long) (seconds * 1000));
            int revenue = db.orders.values().stream().mapToInt(Database.Order::total).sum();
            return Map.of("orders", db.orders.size(), "revenue", revenue,
                    "costMs", System.currentTimeMillis() - start);
        });
    }

    // ---------------- 演示用的管理接口 ----------------

    @PostMapping("/admin/sms-broken")
    public Map<String, Object> setSmsBroken(@RequestParam boolean broken) {
        smsBroken = broken;
        return Map.of("smsBroken", smsBroken);
    }

    @PostMapping("/admin/reset")
    public Map<String, Object> reset() {
        smsBroken = false;
        db.reset();
        return Map.of("message", "数据已重置");
    }

    @ExceptionHandler(ApiException.class)
    public ResponseEntity<Map<String, String>> onApiError(ApiException e) {
        return ResponseEntity.status(e.status()).body(Map.of("error", e.getMessage()));
    }

    private static void sleep(long ms) {
        try {
            Thread.sleep(ms);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }
}
