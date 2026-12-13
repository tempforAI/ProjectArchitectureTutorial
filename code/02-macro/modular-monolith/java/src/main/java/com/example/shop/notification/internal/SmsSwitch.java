package com.example.shop.notification.internal;

import org.springframework.stereotype.Component;

/** 演示开关：模拟短信服务商故障 */
@Component
class SmsSwitch {
    volatile boolean broken = false;
}
