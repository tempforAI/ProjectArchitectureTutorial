package com.example.layered;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

/**
 * 2.2 分层架构的入口。
 * 和 2.1 一样，它仍然是一个单体（一个 jar、一个进程）；区别在于代码内部按「层」分好了工：
 *   controller  表现层：只管 HTTP，把请求翻译成调用、把结果翻译成 JSON
 *   service     业务层：下单的规则都在这里（校验、扣库存、满减、发通知）
 *   repository  数据访问层：只管存取数据，不懂任何业务
 *   domain      各层共用的业务对象（商品、订单）
 */
@SpringBootApplication
public class LayeredShopApplication {
    public static void main(String[] args) {
        SpringApplication.run(LayeredShopApplication.class, args);
    }
}
