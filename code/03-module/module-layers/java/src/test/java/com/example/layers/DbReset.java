package com.example.layers;

import org.springframework.core.io.ClassPathResource;
import org.springframework.jdbc.datasource.init.ResourceDatabasePopulator;

import javax.sql.DataSource;

/** 每个测试前把库恢复成初始数据。不用测试方法上的 @Transactional，因为它会把我们要观察的回滚行为一起包住。 */
final class DbReset {
    private DbReset() {
    }

    static void reset(DataSource dataSource) {
        new ResourceDatabasePopulator(new ClassPathResource("schema.sql"), new ClassPathResource("data.sql"))
                .execute(dataSource);
    }
}
