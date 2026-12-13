package com.example.shop.adapter.out.sms;

import com.example.shop.application.port.out.Notifier;
import com.example.shop.domain.Order;

/**
 * 出站适配器：「发短信」。这里只打印到控制台；
 * 接入真实短信平台时，新写一个适配器实现 Notifier 接口即可，业务核心一行不改。
 */
public class ConsoleSmsNotifier implements Notifier {
    @Override
    public void orderPlaced(Order order) {
        System.out.println("[sms] 给 " + order.userId() + " 发短信：订单 " + order.id() + " 已创建，应付 "
                + order.total() + " 元");
    }
}
