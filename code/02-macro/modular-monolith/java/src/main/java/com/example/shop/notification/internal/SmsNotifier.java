package com.example.shop.notification.internal;

import com.example.shop.admin.ResetRequested;
import com.example.shop.order.OrderPlaced;
import org.springframework.context.event.EventListener;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

/**
 * 通知模块：监听 order 模块的 OrderPlaced 事件，发短信。
 *
 * @ApplicationModuleListener = 事务提交之后 + 异步执行 + 在自己的新事务里运行。所以：
 *   - 下单接口不用等短信发完，直接返回；
 *   - 短信发送失败（抛异常），不会让已经提交的订单回滚；
 *   - 失败的事件留在 event_publication 表里，可以重新投递（见 AdminController）。
 * 对比 2.1：短信一挂，下单就失败。
 */
@Component
class SmsNotifier {
    private final JdbcTemplate jdbc;
    private final SmsSwitch smsSwitch;

    SmsNotifier(JdbcTemplate jdbc, SmsSwitch smsSwitch) {
        this.jdbc = jdbc;
        this.smsSwitch = smsSwitch;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        if (smsSwitch.broken) {
            System.out.println("[notification] 短信服务不可用，订单 " + event.orderId() + " 的短信稍后重发");
            throw new IllegalStateException("短信服务不可用");
        }
        String text = "您的订单 " + event.orderId() + " 已创建，应付 " + event.total() + " 元";
        jdbc.update("INSERT INTO notification_sms (user_id, text) VALUES (?, ?)", event.userId(), text);
        System.out.println("[notification] 已给 " + event.userId() + " 发短信：" + text);
    }

    @EventListener
    void on(ResetRequested e) {
        smsSwitch.broken = false;
        jdbc.update("DELETE FROM notification_sms");
    }
}
