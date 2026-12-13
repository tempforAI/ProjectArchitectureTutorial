package com.example.rdbmsdemo;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

/**
 * MySQL 与 PostgreSQL 实战范例（Java / Spring Boot 3 版）
 *
 * 对应正文：chapters/04-tools/04-mysql-postgresql.md
 * 每个接口路径的第一段是数据库：/mysql/... 或 /pg/...，同一个实验在两个数据库上各跑一遍，方便对比。
 */
@SpringBootApplication
public class RdbmsDemoApplication {
    public static void main(String[] args) {
        SpringApplication.run(RdbmsDemoApplication.class, args);
    }
}
