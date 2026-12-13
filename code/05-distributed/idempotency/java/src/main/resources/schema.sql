DROP TABLE IF EXISTS orders;
DROP TABLE IF EXISTS orders_naive;
DROP TABLE IF EXISTS consumed_message;
DROP TABLE IF EXISTS user_points;

CREATE TABLE orders (
    id          BIGINT AUTO_INCREMENT PRIMARY KEY,
    request_id  VARCHAR(64),                              -- 幂等键（客户端生成）
    user_id     BIGINT NOT NULL,
    product_id  BIGINT NOT NULL,
    amount      DECIMAL(10, 2) NOT NULL,
    status      VARCHAR(16) NOT NULL DEFAULT 'CREATED'    -- CREATED / PAID / CANCELLED
);
-- 关键：幂等键上的唯一索引。并发再多，数据库也只允许插入一行
CREATE UNIQUE INDEX uk_orders_request_id ON orders(request_id);

-- 对照组：没有唯一索引的订单表，用来演示「先查再插」挡不住并发
CREATE TABLE orders_naive (
    id          BIGINT AUTO_INCREMENT PRIMARY KEY,
    request_id  VARCHAR(64),
    user_id     BIGINT NOT NULL,
    product_id  BIGINT NOT NULL,
    amount      DECIMAL(10, 2) NOT NULL
);

-- 消息消费记录：message_id 是主键，同一条消息只能插入一次
CREATE TABLE consumed_message (
    message_id  VARCHAR(64) PRIMARY KEY,
    consumed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE user_points (
    user_id BIGINT PRIMARY KEY,
    points  BIGINT NOT NULL
);
