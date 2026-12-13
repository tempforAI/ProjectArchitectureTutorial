package com.example.serverless;

import org.springframework.boot.autoconfigure.SpringBootApplication;

/**
 * 函数应用本身。注意它没有 main 方法里的 SpringApplication.run：
 * 在函数平台上，是平台（这里是 LocalRuntime）在「新开一个实例」时启动它。
 * 每启动一次 Spring 容器，就是一次真实的冷启动，你能亲眼看到它要多久。
 */
@SpringBootApplication
public class FunctionsApplication {
}
