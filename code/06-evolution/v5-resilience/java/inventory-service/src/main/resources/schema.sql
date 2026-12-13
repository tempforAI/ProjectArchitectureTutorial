-- 库存服务自己的库：只有和库存有关的两张表
CREATE TABLE IF NOT EXISTS inventory (
    product_id BIGINT PRIMARY KEY,
    stock      INT    NOT NULL
);

-- v4 新增：库存流水。一个订单在这里最多一行，用来做到「扣减、释放都幂等」：
--   DEDUCTED 已扣减；RELEASED 已释放（或者「扣减还没到，取消先到了」时留下的占位记录）
CREATE TABLE IF NOT EXISTS inventory_log (
    order_id   BIGINT      PRIMARY KEY,
    product_id BIGINT      NOT NULL,
    quantity   INT         NOT NULL,
    status     VARCHAR(20) NOT NULL,
    updated_at TIMESTAMP   NOT NULL
);
