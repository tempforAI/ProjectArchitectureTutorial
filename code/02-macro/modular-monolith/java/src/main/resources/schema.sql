-- 每个模块只拥有自己的表，表名带上模块前缀，一眼就能看出归属。
-- 规则：模块只能读写自己的表；要用别人的数据，必须调用对方模块的公开接口。

-- catalog 模块（商品目录）
CREATE TABLE IF NOT EXISTS catalog_product (id BIGINT PRIMARY KEY, name VARCHAR(64), price INT);
-- inventory 模块（库存）
CREATE TABLE IF NOT EXISTS inventory_stock (product_id BIGINT PRIMARY KEY, quantity INT);
-- order 模块（订单）
CREATE TABLE IF NOT EXISTS orders_order (id BIGINT AUTO_INCREMENT PRIMARY KEY, user_id VARCHAR(64),
    amount INT, discount INT, total INT, status VARCHAR(16));
CREATE TABLE IF NOT EXISTS orders_line (order_id BIGINT, product_id BIGINT, name VARCHAR(64), price INT, quantity INT);
-- notification 模块（通知）
CREATE TABLE IF NOT EXISTS notification_sms (id BIGINT AUTO_INCREMENT PRIMARY KEY, user_id VARCHAR(64), text VARCHAR(255));
