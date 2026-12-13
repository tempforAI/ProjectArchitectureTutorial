package com.example.shop.application.port.out;

import com.example.shop.domain.Order;

/** 出站端口：通知用户。可以是短信、邮件、站内信，业务核心不关心 */
public interface Notifier {
    void orderPlaced(Order order);
}
