package com.example.shop.notification.internal;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.*;

import java.util.List;
import java.util.Map;

@RestController
class NotificationController {
    private final JdbcTemplate jdbc;
    private final SmsSwitch smsSwitch;

    NotificationController(JdbcTemplate jdbc, SmsSwitch smsSwitch) {
        this.jdbc = jdbc;
        this.smsSwitch = smsSwitch;
    }

    @GetMapping("/notifications")
    List<String> sent() {
        return jdbc.queryForList("SELECT '给 ' || user_id || ' 发短信：' || text FROM notification_sms ORDER BY id", String.class);
    }

    @PostMapping("/admin/sms-broken")
    Map<String, Object> setBroken(@RequestParam boolean broken) {
        smsSwitch.broken = broken;
        return Map.of("smsBroken", broken);
    }
}
