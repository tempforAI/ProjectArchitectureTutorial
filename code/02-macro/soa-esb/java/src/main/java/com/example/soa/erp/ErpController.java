package com.example.soa.erp;

import com.example.soa.xml.XmlMessages;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Profile;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.Map;

/**
 * 库存系统（老 ERP）：只认 XML。一个地址 POST /erp，根元素的名字决定做什么操作，
 * 出错时返回 <fault>，模仿老式 SOAP 服务的风格。它不知道总线、也不知道订单系统的存在。
 */
@RestController
@Profile("erp")
class ErpController {
    record Product(String name, int price) {}

    private static final Map<Integer, Product> PRODUCTS = Map.of(1, new Product("机械键盘", 299),
            2, new Product("无线鼠标", 99), 3, new Product("显示器", 1299));
    private static final Map<Integer, Integer> INITIAL = Map.of(1, 10, 2, 5, 3, 2);
    private final Map<Integer, Integer> stock = new HashMap<>(INITIAL);
    private final long delayMs;

    ErpController(@Value("${soa.erp-delay-ms}") long delayMs) {
        this.delayMs = delayMs;
    }

    @PostMapping(value = "/erp", produces = MediaType.APPLICATION_XML_VALUE)
    ResponseEntity<String> erp(@RequestBody String body) throws InterruptedException {
        XmlMessages.Parsed req = XmlMessages.fromXml(body);
        Thread.sleep(delayMs);                     // 老系统比较慢
        Object pid = req.fields().get("productId");
        if (!(pid instanceof Integer id) || !PRODUCTS.containsKey(id)) {
            return fault("NOT_FOUND", "商品不存在：" + pid);
        }
        Product p = PRODUCTS.get(id);
        synchronized (stock) {
            switch (req.root()) {
                case "getProduct" -> {
                    Map<String, Object> m = new LinkedHashMap<>();
                    m.put("productId", id);
                    m.put("name", p.name());
                    m.put("price", p.price());
                    m.put("stock", stock.get(id));
                    return ok("product", m);
                }
                case "reserve" -> {
                    int qty = (Integer) req.fields().get("quantity");
                    if (stock.get(id) < qty) {
                        return ok("reserveResult", result(false, stock.get(id)));
                    }
                    stock.put(id, stock.get(id) - qty);
                    return ok("reserveResult", result(true, stock.get(id)));
                }
                case "release" -> {                  // 补偿：把扣掉的库存还回去
                    stock.put(id, stock.get(id) + (Integer) req.fields().get("quantity"));
                    return ok("releaseResult", result(true, stock.get(id)));
                }
                default -> {
                    return fault("UNKNOWN_OPERATION", "不支持的操作：" + req.root());
                }
            }
        }
    }

    @PostMapping("/admin/reset")
    Map<String, String> reset() {
        synchronized (stock) {
            stock.clear();
            stock.putAll(INITIAL);
        }
        return Map.of("message", "库存已重置");
    }

    private static Map<String, Object> result(boolean ok, int left) {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("ok", ok);
        m.put("left", left);
        return m;
    }

    private static ResponseEntity<String> ok(String root, Map<String, Object> fields) {
        return ResponseEntity.ok().contentType(MediaType.APPLICATION_XML).body(XmlMessages.toXml(root, fields));
    }

    private static ResponseEntity<String> fault(String code, String message) {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("code", code);
        m.put("message", message);
        return ResponseEntity.status(500).contentType(MediaType.APPLICATION_XML).body(XmlMessages.toXml("fault", m));
    }
}
