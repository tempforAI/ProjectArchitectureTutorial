-- 订单服务自己的库。商品表、库存表已经不在这里了：要价格调商品服务，要扣库存调库存服务

-- 订单。v4 多了两个状态：PENDING（已建单、正在扣库存）和 CANCELLED（扣库存失败或出错，已取消）
CREATE TABLE IF NOT EXISTS orders (
    id            BIGINT AUTO_INCREMENT PRIMARY KEY,
    user_id       BIGINT        NOT NULL,
    product_id    BIGINT        NOT NULL,
    product_name  VARCHAR(100)  NOT NULL,   -- 下单时的商品名快照：商品服务改名不影响历史订单
    quantity      INT           NOT NULL,
    amount        DECIMAL(10,2) NOT NULL,
    status        VARCHAR(20)   NOT NULL,   -- PENDING / UNPAID / PAID / CANCELLED
    cancel_reason VARCHAR(200),
    trade_no      VARCHAR(64),
    created_at    TIMESTAMP     NOT NULL,
    paid_at       TIMESTAMP     NULL
);

-- 下面四张表跟着履约消费者，暂时还在订单服务的库里（将来拆出履约服务时一起搬走）
CREATE TABLE IF NOT EXISTS user_points (
    user_id BIGINT PRIMARY KEY,
    points  INT NOT NULL
);

CREATE TABLE IF NOT EXISTS notification (
    id         BIGINT AUTO_INCREMENT PRIMARY KEY,
    order_id   BIGINT       NOT NULL,
    user_id    BIGINT       NOT NULL,
    content    VARCHAR(200) NOT NULL,
    created_at TIMESTAMP    NOT NULL
);

CREATE TABLE IF NOT EXISTS shipment (
    id          BIGINT AUTO_INCREMENT PRIMARY KEY,
    order_id    BIGINT      NOT NULL UNIQUE,
    tracking_no VARCHAR(64) NOT NULL,
    created_at  TIMESTAMP   NOT NULL
);

CREATE TABLE IF NOT EXISTS consumed_event (
    consumer   VARCHAR(50)  NOT NULL,
    event_id   VARCHAR(100) NOT NULL,
    created_at TIMESTAMP    NOT NULL,
    PRIMARY KEY (consumer, event_id)
);

-- v5 新增：秒杀请求号 → 订单号。秒杀接口只在 Redis 里抢到名额、发出消息，订单是消费者异步建的。
-- request_id 是主键：同一条消息被消费两次，第二次插不进来，就知道「这单已经建过了」（幂等）
CREATE TABLE IF NOT EXISTS seckill_request (
    request_id BIGINT PRIMARY KEY,
    order_id   BIGINT    NOT NULL,
    created_at TIMESTAMP NOT NULL
);
