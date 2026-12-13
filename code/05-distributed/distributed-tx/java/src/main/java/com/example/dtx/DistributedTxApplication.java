package com.example.dtx;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.autoconfigure.jdbc.DataSourceAutoConfiguration;
import org.springframework.scheduling.annotation.EnableScheduling;

/**
 * 分布式事务范例（Java / Spring Boot 版）
 *
 * 对应正文：chapters/05-distributed/04-distributed-transactions.md
 *
 *   - 本地消息表 + Kafka 投递 + 消费者去重：OutboxService、OutboxRelay、PointsConsumer
 *   - 编排式 Saga + 补偿：SagaOrchestrator
 *   - TCC、两阶段提交（2PC）的骨架：../skeletons/
 *
 * 四个「服务」各用一个独立的数据库（Dbs），所以不让 Spring Boot 自动配置那个默认的数据源。
 */
@SpringBootApplication(exclude = DataSourceAutoConfiguration.class)
@EnableScheduling
public class DistributedTxApplication {
    public static void main(String[] args) {
        SpringApplication.run(DistributedTxApplication.class, args);
    }
}
