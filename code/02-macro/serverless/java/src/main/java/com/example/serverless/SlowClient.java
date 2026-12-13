package com.example.serverless;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

/**
 * 模拟函数冷启动时要做的耗时初始化：建立数据库连接池、加载 SDK、读取远程配置……
 * 它是一个单例 Bean，只在 Spring 容器启动（也就是冷启动）时创建一次，之后的热启动直接复用。
 */
@Component
public class SlowClient {
    public SlowClient(@Value("${SIMULATED_INIT_MS:400}") long initMs) throws InterruptedException {
        Thread.sleep(initMs);
    }
}
