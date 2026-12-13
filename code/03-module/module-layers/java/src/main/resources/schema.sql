DROP TABLE IF EXISTS order_line;
DROP TABLE IF EXISTS orders;
DROP TABLE IF EXISTS product;

CREATE TABLE product (
    sku         VARCHAR(32) PRIMARY KEY,
    name        VARCHAR(64) NOT NULL,
    price_cents BIGINT      NOT NULL,
    stock       INT         NOT NULL
);

CREATE TABLE orders (
    id          BIGINT AUTO_INCREMENT PRIMARY KEY,
    status      VARCHAR(16) NOT NULL,
    total_cents BIGINT      NOT NULL,
    source      VARCHAR(16) NOT NULL   -- rich 或 anemic，方便对比两种写法落库的结果
);

CREATE TABLE order_line (
    order_id         BIGINT      NOT NULL,
    sku              VARCHAR(32) NOT NULL,
    name             VARCHAR(64) NOT NULL,
    unit_price_cents BIGINT      NOT NULL,
    quantity         INT         NOT NULL
);
