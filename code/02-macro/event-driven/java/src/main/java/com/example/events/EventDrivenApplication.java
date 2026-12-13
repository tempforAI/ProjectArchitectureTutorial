package com.example.events;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

/** 启动类。APP_ROLE 环境变量决定这个进程扮演哪个服务（见 application.yml） */
@SpringBootApplication
public class EventDrivenApplication {
    public static void main(String[] args) {
        SpringApplication.run(EventDrivenApplication.class, args);
    }
}
