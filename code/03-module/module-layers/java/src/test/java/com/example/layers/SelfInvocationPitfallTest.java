package com.example.layers;

import com.example.layers.domain.DomainException;
import com.example.layers.pitfall.SelfInvocationOrderService;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.simple.JdbcClient;

import javax.sql.DataSource;
import java.util.LinkedHashMap;
import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@SpringBootTest
class SelfInvocationPitfallTest {
    @Autowired
    SelfInvocationOrderService service;
    @Autowired
    JdbcClient jdbc;
    @Autowired
    DataSource dataSource;

    @BeforeEach
    void reset() {
        DbReset.reset(dataSource);
    }

    @Test
    void selfInvocationSkipsTransaction() {
        Map<String, Integer> items = new LinkedHashMap<>();
        items.put("PEN", 2);
        items.put("MUG", 5);
        assertThatThrownBy(() -> service.deductAll(items)).isInstanceOf(DomainException.class);
        int pen = jdbc.sql("SELECT stock FROM product WHERE sku = 'PEN'").query(Integer.class).single();
        // 反例的证据：本该回滚到 100，实际停在 98
        assertThat(pen).as("自调用让 @Transactional 失效，第一件的扣减没有回滚").isEqualTo(98);
    }

    @Test
    void callingThroughProxyRollsBack() {
        Map<String, Integer> items = new LinkedHashMap<>();
        items.put("PEN", 2);
        items.put("MUG", 5);
        // 直接从外部调 doDeduct，经过了代理，事务生效
        assertThatThrownBy(() -> service.doDeduct(items)).isInstanceOf(DomainException.class);
        int pen = jdbc.sql("SELECT stock FROM product WHERE sku = 'PEN'").query(Integer.class).single();
        assertThat(pen).isEqualTo(100);
    }
}
