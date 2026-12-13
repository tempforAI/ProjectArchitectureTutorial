package com.example.esdemo;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.scheduling.annotation.EnableScheduling;

/**
 * Elasticsearch 实战范例（Java / Spring Boot 3 版）
 *
 * 对应正文：chapters/04-tools/05-elasticsearch.md
 * 接口和 Python 版一一对应，见 ApiController。
 */
@SpringBootApplication
@EnableScheduling   // 打开定时任务：发件箱同步线程靠它每 0.5 秒跑一次
public class EsDemoApplication {
    public static void main(String[] args) {
        SpringApplication.run(EsDemoApplication.class, args);
    }
}
