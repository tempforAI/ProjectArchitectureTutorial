package com.example.cqrs;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

/**
 * CQRS + 事件溯源范例的入口。
 *
 * 整个程序分成两半：
 *   写的一半（命令端）：收到「下单、付款、发货、取消」这类命令，校验规则，产生事件，追加到事件存储。
 *   读的一半（查询端）：订阅事件，把它们「投影」成适合查询的读模型（订单列表、销售统计）。
 * 两半之间只通过事件联系，这就是 CQRS 的「读写分离」。
 */
@SpringBootApplication
public class CqrsApplication {
    public static void main(String[] args) {
        SpringApplication.run(CqrsApplication.class, args);
    }
}
