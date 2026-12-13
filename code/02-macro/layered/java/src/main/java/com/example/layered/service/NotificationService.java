package com.example.layered.service;

import org.springframework.stereotype.Service;

import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;

/** 通知（发短信）。真实项目里这里会调用短信服务商的 SDK */
@Service
public class NotificationService {
    private final List<String> sent = new CopyOnWriteArrayList<>();

    public void sendSms(String userId, String text) {
        System.out.println("  [service] 发短信给 " + userId);
        sent.add("给 " + userId + " 发短信：" + text);
    }

    public List<String> sent() {
        return sent;
    }

    public void reset() {
        sent.clear();
    }
}
