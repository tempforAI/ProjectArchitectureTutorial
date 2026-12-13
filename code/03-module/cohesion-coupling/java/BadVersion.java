import java.time.LocalDate;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/**
 * 反面教材：一个「什么都管」的下单服务（俗称上帝类）。
 *
 * 运行：java BadVersion.java
 *
 * 看点：
 *  1. 低内聚：下单、算价、扣库存、拼 SQL、发短信、导出报表、重置密码……全挤在一个类里，
 *     它们之间几乎没有关系，只是「都放这儿了」。
 *  2. 高耦合：方法内部直接 new 具体的短信客户端、直接改别人的「表」，
 *     想换一种通知方式、想单独测一下价格算得对不对，都做不到。
 */
public class BadVersion {

    /** 「真实」的短信网关：每发一条都要花钱。这里用打印模拟。 */
    static class SmsGateway {
        static int sent = 0;

        void send(String phone, String text) {
            sent++;
            System.out.println("    📱 [真实短信网关] 向 " + phone + " 发送：" + text + "（扣费 0.05 元）");
        }
    }

    /** 「真实」的邮件服务器 */
    static class SmtpMailer {
        void mail(String to, String subject) {
            System.out.println("    📧 [真实邮件服务器] 发给 " + to + "：" + subject);
        }
    }

    /**
     * 上帝类。注意它的字段：库存表、订单表、用户表都直接放在这里，
     * 任何方法都能随手改，谁改坏了很难查。
     */
    static class OrderService {
        // 「数据库表」直接当成字段用（公共数据耦合：谁都能改）
        final Map<String, Integer> stockTable = new HashMap<>(Map.of("SKU-APPLE", 10, "SKU-MILK", 2));
        final Map<String, Long> priceTable = new HashMap<>(Map.of("SKU-APPLE", 500L, "SKU-MILK", 1200L));
        final Map<String, String> userPhone = new HashMap<>(Map.of("u1", "138****0001"));
        final Map<String, String> userPassword = new HashMap<>(Map.of("u1", "123456"));
        final List<String> orderTable = new ArrayList<>();
        final List<String> sqlLog = new ArrayList<>();

        /**
         * 下单。一个方法 60 多行，做了 7 件事。
         * 参数 notifyType 是「控制耦合」：调用方要知道我内部有几种通知方式。
         */
        public String placeOrder(String userId, String level, Map<String, Integer> items,
                                 String coupon, String notifyType) {
            // 1. 校验
            if (items == null || items.isEmpty()) {
                return "ERROR:购物车是空的";
            }
            // 2. 查库存（直接读表）
            for (Map.Entry<String, Integer> e : items.entrySet()) {
                Integer left = stockTable.get(e.getKey());
                if (left == null || left < e.getValue()) {
                    return "ERROR:" + e.getKey() + " 库存不足";
                }
            }
            // 3. 算价格（会员折扣 + 优惠券，规则和其他代码搅在一起）
            long total = 0;
            for (Map.Entry<String, Integer> e : items.entrySet()) {
                total += priceTable.get(e.getKey()) * e.getValue();
            }
            if ("GOLD".equals(level)) {
                total = total * 90 / 100;
            } else if ("SILVER".equals(level)) {
                total = total * 95 / 100;
            }
            if ("MINUS20".equals(coupon) && total >= 10000) {
                total -= 2000;
            }
            // 4. 扣库存（直接改表）
            for (Map.Entry<String, Integer> e : items.entrySet()) {
                stockTable.put(e.getKey(), stockTable.get(e.getKey()) - e.getValue());
            }
            // 5. 存订单：手工拼 SQL（和具体数据库绑死）
            String orderId = "O" + (orderTable.size() + 1);
            sqlLog.add("INSERT INTO t_order(id,user_id,total) VALUES('" + orderId + "','" + userId + "'," + total + ")");
            orderTable.add(orderId);
            // 6. 发通知：直接 new 具体的类（换成微信通知？只能改这里）
            if ("sms".equals(notifyType)) {
                new SmsGateway().send(userPhone.get(userId), "订单 " + orderId + " 已创建，金额 " + total / 100.0 + " 元");
            } else if ("email".equals(notifyType)) {
                new SmtpMailer().mail(userId + "@example.com", "订单 " + orderId + " 已创建");
            }
            // 7. 顺手加积分、打日志
            System.out.println("    [日志] " + LocalDate.now() + " 用户 " + userId + " 下单 " + orderId);
            return orderId + ":" + total;
        }

        /** 和下单毫无关系的功能也塞在这里（偶然内聚） */
        public String exportDailyReport() {
            return "日报：今日订单 " + orderTable.size() + " 笔";
        }

        public void resetPassword(String userId, String newPassword) {
            userPassword.put(userId, newPassword);
        }
    }

    public static void main(String[] args) {
        OrderService service = new OrderService();

        System.out.println("场景 1：我只想测一下「金卡会员 9 折 + 满 100 减 20」算得对不对");
        System.out.println("  可价格计算藏在 placeOrder 中间，没法单独调用，只能真的下一单：");
        String r = service.placeOrder("u1", "GOLD", Map.of("SKU-APPLE", 4, "SKU-MILK", 1), "MINUS20", "sms");
        System.out.println("  结果：" + r + "（3200 分 × 0.9 = 2880 分，不满 100 元，券不生效）");
        System.out.println("  副作用：库存被扣了（苹果剩 " + service.stockTable.get("SKU-APPLE") + "），"
                + "还真的发了 " + SmsGateway.sent + " 条短信，花了钱！");

        System.out.println();
        System.out.println("场景 2：产品经理说「通知改成微信」");
        System.out.println("  要改的地方：placeOrder 第 6 步的 if-else、调用方传的 notifyType 字符串、");
        System.out.println("  所有调用 placeOrder 的代码……而 placeOrder 里还有算价、扣库存，改错一行就出事故。");

        System.out.println();
        System.out.println("场景 3：别的同事想复用「会员折扣」的算法做一个「价格试算」页面");
        System.out.println("  做不到：折扣规则和扣库存、发短信写在同一个方法里，只能复制粘贴一份，");
        System.out.println("  以后折扣规则一改，两份代码就不一致了。");

        System.out.println();
        System.out.println("场景 4：一个类里放了互不相干的东西");
        System.out.println("  " + service.exportDailyReport() + "；resetPassword 也在这个类里。");
        System.out.println("  做报表的同事和做账号的同事，都要来改 OrderService，天天代码冲突。");
    }
}
