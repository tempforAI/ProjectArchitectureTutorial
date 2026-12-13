package com.example.layers.domain;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

/**
 * 充血模型的订单：数据和守护数据的规则住在一起。
 *
 * 不变量（任何时候都必须成立）：
 *   1. 同一个商品合并成一行，合并后单行数量不超过 99
 *   2. 最多 20 行
 *   3. 应付总额不超过 5 万元
 *   4. 提交时至少有一行
 *
 * 外面只能通过 addLine / place 改它，拿不到可写的 lines 列表，
 * 所以「绕过规则直接 set」这件事在编译期就被挡住了。
 */
public class Order {
    public static final int MAX_LINES = 20;
    public static final int MAX_QUANTITY_PER_LINE = 99;
    public static final long MAX_TOTAL_CENTS = 5_000_000L; // 5 万元

    public enum Status { DRAFT, PLACED }

    private Long id;
    private Status status = Status.DRAFT;
    private final List<OrderLine> lines = new ArrayList<>();

    public static Order draft() {
        return new Order();
    }

    /** 仓储从数据库还原对象时用，不走业务校验，因为存进去的数据当初已经校验过。 */
    public static Order restore(long id, Status status, List<OrderLine> lines) {
        Order o = new Order();
        o.id = id;
        o.status = status;
        o.lines.addAll(lines);
        return o;
    }

    public void addLine(Product product, int quantity) {
        if (status != Status.DRAFT) {
            throw new DomainException("ORDER_NOT_EDITABLE", "订单已提交，不能再加商品");
        }
        if (quantity <= 0) {
            // web 层的 @Min(1) 已经挡过一次，这里再挡一次：领域对象不能假设调用方都守规矩
            throw new DomainException("INVALID_QUANTITY", "数量必须大于 0");
        }
        // 先在副本上改，全部检查通过才替换：失败时订单保持原样，不会留下半个改动
        List<OrderLine> next = new ArrayList<>(lines);
        int index = indexOf(product.sku());
        if (index >= 0) {
            OrderLine old = next.get(index);
            int merged = old.quantity() + quantity;
            checkLineQuantity(product.sku(), merged);
            next.set(index, new OrderLine(old.sku(), old.name(), old.unitPriceCents(), merged));
        } else {
            if (next.size() >= MAX_LINES) {
                throw new DomainException("TOO_MANY_LINES", "一张订单最多 " + MAX_LINES + " 种商品");
            }
            checkLineQuantity(product.sku(), quantity);
            next.add(new OrderLine(product.sku(), product.name(), product.priceCents(), quantity));
        }
        long total = next.stream().mapToLong(OrderLine::subtotalCents).sum();
        if (total > MAX_TOTAL_CENTS) {
            throw new DomainException("TOTAL_LIMIT", "单笔订单不能超过 5 万元，请拆单");
        }
        lines.clear();
        lines.addAll(next);
    }

    public void place() {
        if (lines.isEmpty()) {
            throw new DomainException("EMPTY_ORDER", "订单里至少要有一件商品");
        }
        if (status != Status.DRAFT) {
            throw new DomainException("ORDER_NOT_EDITABLE", "订单已经提交过了");
        }
        status = Status.PLACED;
    }

    public long totalCents() {
        return lines.stream().mapToLong(OrderLine::subtotalCents).sum();
    }

    private void checkLineQuantity(String sku, int quantity) {
        if (quantity > MAX_QUANTITY_PER_LINE) {
            throw new DomainException("LINE_QUANTITY_LIMIT",
                    sku + " 合并后数量 " + quantity + " 超过单行上限 " + MAX_QUANTITY_PER_LINE);
        }
    }

    private int indexOf(String sku) {
        for (int i = 0; i < lines.size(); i++) {
            if (lines.get(i).sku().equals(sku)) {
                return i;
            }
        }
        return -1;
    }

    public Long id() { return id; }
    public Status status() { return status; }
    public List<OrderLine> lines() { return Collections.unmodifiableList(lines); }

    /** 只给仓储在 INSERT 之后回填自增主键用。 */
    public void assignId(long id) {
        if (this.id != null) {
            throw new IllegalStateException("id 已经分配过了");
        }
        this.id = id;
    }
}
