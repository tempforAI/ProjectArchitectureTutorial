-- 商品服务自己的库：只有商品表。库存在库存服务的库里，这里不能 JOIN 了
CREATE TABLE IF NOT EXISTS product (
    id          BIGINT AUTO_INCREMENT PRIMARY KEY,
    name        VARCHAR(100)   NOT NULL,
    price       DECIMAL(10, 2) NOT NULL,
    description VARCHAR(500)
);
