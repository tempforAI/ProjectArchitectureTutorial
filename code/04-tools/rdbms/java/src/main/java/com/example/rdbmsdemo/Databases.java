package com.example.rdbmsdemo;

import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.http.HttpStatus;

import java.sql.Connection;
import java.sql.SQLException;
import java.util.Map;

/**
 * 两个连接池：一个连 MySQL，一个连 PostgreSQL。
 * 连接池是「懒」的：启动时不连数据库，第一次用到才连，所以只启动其中一个数据库也能跑。
 */
@Component
public class Databases implements AutoCloseable {

    private final Map<String, HikariDataSource> pools;

    public Databases(@Value("${demo.mysql.url}") String mysqlUrl,
                     @Value("${demo.mysql.username}") String mysqlUser,
                     @Value("${demo.mysql.password}") String mysqlPassword,
                     @Value("${demo.pg.url}") String pgUrl,
                     @Value("${demo.pg.username}") String pgUser,
                     @Value("${demo.pg.password}") String pgPassword) {
        this.pools = Map.of(
                "mysql", pool("mysql", mysqlUrl, mysqlUser, mysqlPassword),
                "pg", pool("pg", pgUrl, pgUser, pgPassword));
    }

    private static HikariDataSource pool(String name, String url, String user, String password) {
        HikariConfig c = new HikariConfig();
        c.setPoolName(name);
        c.setJdbcUrl(url);
        c.setUsername(user);
        c.setPassword(password);
        c.setMaximumPoolSize(25);            // 抢库存实验用 20 个线程，留点余量
        c.setInitializationFailTimeout(-1);  // 启动时不检查数据库是否可用
        return new HikariDataSource(c);
    }

    /** 拿一条连接，默认自动提交。用完要 close（放回连接池） */
    public Connection get(String db) throws SQLException {
        HikariDataSource ds = pools.get(db);
        if (ds == null) {
            throw new ResponseStatusException(HttpStatus.NOT_FOUND, "db 只能是 mysql 或 pg");
        }
        return ds.getConnection();
    }

    @Override
    public void close() {
        pools.values().forEach(HikariDataSource::close);
    }
}
