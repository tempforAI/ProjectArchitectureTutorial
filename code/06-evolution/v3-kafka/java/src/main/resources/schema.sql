-- 第一版的全部数据都在一个数据库里。表按「业务模块」分组，
-- 模块之间不跨模块直接改别人的表（v4 拆微服务时，就沿着这些分组切开）。

-- 【商品模块】
CREATE TABLE IF NOT EXISTS product (
    id          BIGINT PRIMARY KEY,
    name        VARCHAR(100)  NOT NULL,
    price       DECIMAL(10,2) NOT NULL,
    description VARCHAR(500)
);

-- 【库存模块】库存单独一张表：它的读写频率和商品信息完全不同
CREATE TABLE IF NOT EXISTS inventory (
    product_id BIGINT PRIMARY KEY,
    stock      INT NOT NULL
);

-- 【订单模块】
CREATE TABLE IF NOT EXISTS orders (
    id         BIGINT AUTO_INCREMENT PRIMARY KEY,
    user_id    BIGINT        NOT NULL,
    product_id BIGINT        NOT NULL,
    quantity   INT           NOT NULL,
    amount     DECIMAL(10,2) NOT NULL,
    status     VARCHAR(20)   NOT NULL,   -- UNPAID 待支付 / PAID 已支付
    trade_no   VARCHAR(64),              -- 支付平台的流水号
    created_at TIMESTAMP     NOT NULL,
    paid_at    TIMESTAMP     NULL
);

-- 【会员模块】积分
CREATE TABLE IF NOT EXISTS user_points (
    user_id BIGINT PRIMARY KEY,
    points  INT NOT NULL
);

-- 【通知模块】发出去的短信记录
CREATE TABLE IF NOT EXISTS notification (
    id         BIGINT AUTO_INCREMENT PRIMARY KEY,
    order_id   BIGINT       NOT NULL,
    user_id    BIGINT       NOT NULL,
    content    VARCHAR(200) NOT NULL,
    created_at TIMESTAMP    NOT NULL
);

-- 【物流模块】一个订单只能有一个物流单（UNIQUE）
CREATE TABLE IF NOT EXISTS shipment (
    id          BIGINT AUTO_INCREMENT PRIMARY KEY,
    order_id    BIGINT      NOT NULL UNIQUE,
    tracking_no VARCHAR(64) NOT NULL,
    created_at  TIMESTAMP   NOT NULL
);

-- 【v3 新增】消费记录表：每个消费者处理过哪些事件。
-- 主键 (consumer, event_id) 保证同一个消费者对同一个事件只处理一次，这就是「幂等消费」
CREATE TABLE IF NOT EXISTS consumed_event (
    consumer   VARCHAR(50)  NOT NULL,
    event_id   VARCHAR(100) NOT NULL,
    created_at TIMESTAMP    NOT NULL,
    PRIMARY KEY (consumer, event_id)
);
