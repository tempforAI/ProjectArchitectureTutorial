package com.example.layers;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

/**
 * 3.6 模块内部的分层。
 *
 * 包结构就是分层：
 *   web            接 HTTP：DTO、格式校验、异常转状态码，不写业务规则
 *   application    编排一次用例：开事务、调仓储、调领域对象，不写业务规则
 *   domain         业务规则本身：Order 自己守住不变量，不认识 HTTP 也不认识 SQL
 *   infrastructure 仓储的 JDBC 实现，只管「怎么存」
 *   anemic         同一个需求的贫血写法，规则全堆在 Service 里，用来对比
 *   pitfall        @Transactional 自调用失效的反例
 */
@SpringBootApplication
public class LayersApplication {
    public static void main(String[] args) {
        SpringApplication.run(LayersApplication.class, args);
    }
}
