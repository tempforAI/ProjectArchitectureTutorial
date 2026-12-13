package com.example.layers;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.ResultActions;

import javax.sql.DataSource;

import static org.assertj.core.api.Assertions.assertThat;
import static org.hamcrest.Matchers.hasItem;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

/**
 * 每个场景都对充血版 /api/orders 和贫血版 /api/anemic/orders 各跑一遍：
 * 两种写法对外行为一致，差别只在代码组织。
 */
@SpringBootTest
@AutoConfigureMockMvc
class OrderLayersTest {
    @Autowired
    MockMvc mvc;
    @Autowired
    JdbcClient jdbc;
    @Autowired
    DataSource dataSource;

    @BeforeEach
    void reset() {
        DbReset.reset(dataSource);
    }

    private ResultActions place(String base, String json) throws Exception {
        return mvc.perform(post(base).contentType(MediaType.APPLICATION_JSON).content(json));
    }

    private int stock(String sku) {
        return jdbc.sql("SELECT stock FROM product WHERE sku = ?").param(sku).query(Integer.class).single();
    }

    private int orderCount() {
        return jdbc.sql("SELECT COUNT(*) FROM orders").query(Integer.class).single();
    }

    @ParameterizedTest
    @ValueSource(strings = {"/api/orders", "/api/anemic/orders"})
    @DisplayName("正常下单：同款合并、算对总额、扣库存")
    void placeOk(String base) throws Exception {
        place(base, """
                {"items":[{"sku":"PEN","quantity":2},{"sku":"BOOK","quantity":1},{"sku":"PEN","quantity":3}]}
                """)
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.status").value("PLACED"))
                .andExpect(jsonPath("$.totalCents").value(5 * 1500 + 4500))
                .andExpect(jsonPath("$.total").value("120.00"))
                .andExpect(jsonPath("$.lines.length()").value(2));
        assertThat(stock("PEN")).isEqualTo(95);
        assertThat(stock("BOOK")).isEqualTo(9);
        assertThat(orderCount()).isEqualTo(1);
    }

    @ParameterizedTest
    @ValueSource(strings = {"/api/orders", "/api/anemic/orders"})
    @DisplayName("格式校验在 web 层：数量 0 和空 sku 直接 400，不进 Service")
    void formatValidation(String base) throws Exception {
        place(base, """
                {"items":[{"sku":"","quantity":0}]}
                """)
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.code").value("INVALID_REQUEST"))
                .andExpect(jsonPath("$.fields", hasItem("items[0].quantity: 数量至少为 1")))
                .andExpect(jsonPath("$.fields", hasItem("items[0].sku: sku 不能为空")));
        place(base, "{\"items\":[]}").andExpect(status().isBadRequest());
        assertThat(orderCount()).isZero();
    }

    @ParameterizedTest
    @ValueSource(strings = {"/api/orders", "/api/anemic/orders"})
    @DisplayName("业务规则在领域层：每行 60 都合法，合并成 120 才违规，DTO 看不出来")
    void mergedQuantityRule(String base) throws Exception {
        place(base, """
                {"items":[{"sku":"PEN","quantity":60},{"sku":"PEN","quantity":60}]}
                """)
                .andExpect(status().isUnprocessableEntity())
                .andExpect(jsonPath("$.code").value("LINE_QUANTITY_LIMIT"));
        assertThat(stock("PEN")).isEqualTo(100);
    }

    @ParameterizedTest
    @ValueSource(strings = {"/api/orders", "/api/anemic/orders"})
    @DisplayName("业务规则：11 台电视 54989 元，超过 5 万上限")
    void totalLimit(String base) throws Exception {
        place(base, """
                {"items":[{"sku":"TV","quantity":11}]}
                """)
                .andExpect(status().isUnprocessableEntity())
                .andExpect(jsonPath("$.code").value("TOTAL_LIMIT"));
    }

    @ParameterizedTest
    @ValueSource(strings = {"/api/orders", "/api/anemic/orders"})
    @DisplayName("不存在的商品：422")
    void unknownProduct(String base) throws Exception {
        place(base, """
                {"items":[{"sku":"NOPE","quantity":1}]}
                """)
                .andExpect(status().isUnprocessableEntity())
                .andExpect(jsonPath("$.code").value("PRODUCT_NOT_FOUND"));
    }

    @ParameterizedTest
    @ValueSource(strings = {"/api/orders", "/api/anemic/orders"})
    @DisplayName("事务边界：笔扣成功、杯子库存不足，笔的库存要回滚，订单不落库")
    void rollbackWhenSecondItemFails(String base) throws Exception {
        place(base, """
                {"items":[{"sku":"PEN","quantity":2},{"sku":"MUG","quantity":5}]}
                """)
                .andExpect(status().isUnprocessableEntity())
                .andExpect(jsonPath("$.code").value("INSUFFICIENT_STOCK"));
        assertThat(stock("PEN")).as("第一件的扣减被回滚").isEqualTo(100);
        assertThat(stock("MUG")).isEqualTo(1);
        assertThat(orderCount()).isZero();
    }

    @Test
    @DisplayName("查询：下单后能按 id 查回来，查不到返回 404")
    void getOrder() throws Exception {
        String body = place("/api/orders", """
                {"items":[{"sku":"BOOK","quantity":2}]}
                """).andExpect(status().isCreated()).andReturn().getResponse().getContentAsString();
        long id = Long.parseLong(body.replaceAll(".*\"id\":(\\d+).*", "$1"));
        mvc.perform(get("/api/orders/" + id))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.totalCents").value(9000))
                .andExpect(jsonPath("$.lines[0].name").value("设计模式"));
        mvc.perform(get("/api/orders/9999"))
                .andExpect(status().isNotFound())
                .andExpect(jsonPath("$.code").value("ORDER_NOT_FOUND"));
    }
}
