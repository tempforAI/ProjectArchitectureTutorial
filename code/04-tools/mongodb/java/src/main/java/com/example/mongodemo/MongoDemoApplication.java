package com.example.mongodemo;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

/**
 * MongoDB 实战范例（Java / Spring Boot 3 版）
 *
 * 对应正文：chapters/04-tools/06-mongodb.md
 * 接口和 Python 版一一对应，见 ApiController。
 */
@SpringBootApplication
public class MongoDemoApplication {
    public static void main(String[] args) {
        SpringApplication.run(MongoDemoApplication.class, args);
    }
}
