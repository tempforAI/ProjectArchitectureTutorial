package com.example.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.scheduling.annotation.EnableAsync;

/**
 * 2.3 模块化单体的入口。
 *
 * 仍然是一个 jar、一个进程、一个数据库，但代码按「业务」分成了几个模块：
 *   catalog       商品目录
 *   inventory     库存
 *   order         订单（下单流程在这里，它调用 catalog 和 inventory 的公开接口）
 *   notification  通知（监听 order 发出的 OrderPlaced 事件，自己决定发什么短信）
 *   admin         演示用的管理接口（重置数据、查看和重发失败的事件）
 *
 * Spring Modulith 的约定：根包（com.example.shop）下的每个直接子包就是一个模块；
 * 模块根包里的类型是「公开接口」，子包（比如 internal）里的类型是「内部实现」，别的模块不许碰。
 * ModularityTest 会在 mvn test 时检查这条规则。
 */
@SpringBootApplication
@EnableAsync   // 让 @ApplicationModuleListener 真正异步执行：下单接口不用等短信发完
public class ShopApplication {
    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
