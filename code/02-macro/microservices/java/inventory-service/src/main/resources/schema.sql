-- 库存服务自己的表。只有库存服务能读写它们。
CREATE TABLE IF NOT EXISTS stock (
    product_id   BIGINT PRIMARY KEY,
    name         VARCHAR(100) NOT NULL,
    available    INT NOT NULL CHECK (available >= 0),   -- 还能卖的数量
    reserved     INT NOT NULL DEFAULT 0                  -- 已经被订单占用的数量
);

-- 预留记录：每个订单占用了多少库存。order_ref 做主键，同一个订单重复请求也只扣一次（幂等）
CREATE TABLE IF NOT EXISTS reservation (
    order_ref    VARCHAR(64) PRIMARY KEY,
    product_id   BIGINT NOT NULL,
    quantity     INT NOT NULL,
    status       VARCHAR(16) NOT NULL,                   -- RESERVED / RELEASED
    created_at   TIMESTAMP NOT NULL DEFAULT now()
);

INSERT INTO stock (product_id, name, available) VALUES
    (1, '机械键盘', 10),
    (2, '无线鼠标', 5),
    (3, '显示器', 2)
ON CONFLICT (product_id) DO NOTHING;
