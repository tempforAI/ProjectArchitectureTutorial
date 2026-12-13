package com.example.layers;

import com.example.layers.domain.DomainException;
import com.example.layers.domain.Order;
import com.example.layers.domain.Product;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

/** 充血模型的好处之一：业务规则不用启动 Spring、不用数据库就能测，毫秒级。 */
class OrderDomainTest {
    private final Product pen = new Product("PEN", "中性笔", 1500);

    @Test
    void mergesSameSku() {
        Order order = Order.draft();
        order.addLine(pen, 2);
        order.addLine(pen, 3);
        assertThat(order.lines()).hasSize(1);
        assertThat(order.lines().get(0).quantity()).isEqualTo(5);
        assertThat(order.totalCents()).isEqualTo(7500);
    }

    @Test
    void rejectsMergedQuantityOver99() {
        Order order = Order.draft();
        order.addLine(pen, 60);
        assertThatThrownBy(() -> order.addLine(pen, 60))
                .isInstanceOf(DomainException.class)
                .extracting("code").isEqualTo("LINE_QUANTITY_LIMIT");
        assertThat(order.lines().get(0).quantity()).as("失败时不改状态").isEqualTo(60);
    }

    @Test
    void totalLimitLeavesOrderUnchanged() {
        Product tv = new Product("TV", "电视机", 499900);
        Order order = Order.draft();
        order.addLine(tv, 10);
        assertThatThrownBy(() -> order.addLine(tv, 1)).extracting("code").isEqualTo("TOTAL_LIMIT");
        assertThat(order.lines().get(0).quantity()).isEqualTo(10);
        assertThat(order.totalCents()).isEqualTo(4_999_000);
    }

    @Test
    void rejectsMoreThan20Lines() {
        Order order = Order.draft();
        for (int i = 0; i < 20; i++) {
            order.addLine(new Product("SKU" + i, "商品" + i, 100), 1);
        }
        assertThatThrownBy(() -> order.addLine(new Product("SKU20", "商品20", 100), 1))
                .extracting("code").isEqualTo("TOO_MANY_LINES");
    }

    @Test
    void cannotPlaceEmptyOrEditAfterPlaced() {
        assertThatThrownBy(() -> Order.draft().place()).extracting("code").isEqualTo("EMPTY_ORDER");
        Order order = Order.draft();
        order.addLine(pen, 1);
        order.place();
        assertThat(order.status()).isEqualTo(Order.Status.PLACED);
        assertThatThrownBy(() -> order.addLine(pen, 1)).extracting("code").isEqualTo("ORDER_NOT_EDITABLE");
    }

    @Test
    void linesAreReadOnlyFromOutside() {
        Order order = Order.draft();
        order.addLine(pen, 1);
        assertThatThrownBy(() -> order.lines().clear()).isInstanceOf(UnsupportedOperationException.class);
    }
}
