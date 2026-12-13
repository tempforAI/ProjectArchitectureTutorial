package com.example.idlock;

import org.apache.curator.framework.CuratorFramework;
import org.apache.curator.framework.CuratorFrameworkFactory;
import org.apache.curator.retry.ExponentialBackoffRetry;
import org.redisson.Redisson;
import org.redisson.api.RedissonClient;
import org.redisson.config.Config;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

/** Redisson 和 Curator（ZooKeeper）客户端 */
@Configuration
public class ClientConfig {

    @Bean(destroyMethod = "shutdown")
    public RedissonClient redisson(@Value("${spring.data.redis.host}") String host,
                                   @Value("${spring.data.redis.port}") int port) {
        Config config = new Config();
        config.useSingleServer().setAddress("redis://" + host + ":" + port);
        return Redisson.create(config);
    }

    @Bean(destroyMethod = "close")
    public CuratorFramework curator(@Value("${app.zk-hosts}") String zkHosts) throws InterruptedException {
        CuratorFramework client = CuratorFrameworkFactory.newClient(zkHosts, new ExponentialBackoffRetry(1000, 3));
        client.start();
        client.blockUntilConnected();
        return client;
    }
}
