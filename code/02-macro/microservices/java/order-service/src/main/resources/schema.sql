-- 订单服务自己的表。注意这里没有「外键」指向商品表：商品表在另一个服务的数据库里，根本连不过去
CREATE TABLE IF NOT EXISTS orders (
    id            BIGSERIAL PRIMARY KEY,
    order_ref     VARCHAR(64) NOT NULL UNIQUE,   -- 订单的业务编号，也用来和库存服务对账
    user_id       BIGINT NOT NULL,
    product_id    BIGINT NOT NULL,
    product_name  VARCHAR(100) NOT NULL,         -- 下单时把商品名「抄」一份过来，查订单时就不用再问库存服务
    quantity      INT NOT NULL,
    status        VARCHAR(16) NOT NULL,
    created_at    TIMESTAMP NOT NULL DEFAULT now()
);
