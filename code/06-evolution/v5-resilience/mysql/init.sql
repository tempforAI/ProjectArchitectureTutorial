-- MySQL 第一次启动时执行。和 v4 一样：三个有数据库的服务、两种语言，一共 6 个库，每个服务一个只能访问自己库的账号。
-- 推荐服务（v5 新增）没有数据库。
CREATE DATABASE IF NOT EXISTS product_java     DEFAULT CHARACTER SET utf8mb4;
CREATE DATABASE IF NOT EXISTS inventory_java   DEFAULT CHARACTER SET utf8mb4;
CREATE DATABASE IF NOT EXISTS order_java       DEFAULT CHARACTER SET utf8mb4;
CREATE DATABASE IF NOT EXISTS product_python   DEFAULT CHARACTER SET utf8mb4;
CREATE DATABASE IF NOT EXISTS inventory_python DEFAULT CHARACTER SET utf8mb4;
CREATE DATABASE IF NOT EXISTS order_python     DEFAULT CHARACTER SET utf8mb4;

CREATE USER IF NOT EXISTS 'product_svc'@'%'   IDENTIFIED BY 'product_pwd';
CREATE USER IF NOT EXISTS 'inventory_svc'@'%' IDENTIFIED BY 'inventory_pwd';
CREATE USER IF NOT EXISTS 'order_svc'@'%'     IDENTIFIED BY 'order_pwd';

GRANT ALL PRIVILEGES ON product_java.*     TO 'product_svc'@'%';
GRANT ALL PRIVILEGES ON product_python.*   TO 'product_svc'@'%';
GRANT ALL PRIVILEGES ON inventory_java.*   TO 'inventory_svc'@'%';
GRANT ALL PRIVILEGES ON inventory_python.* TO 'inventory_svc'@'%';
GRANT ALL PRIVILEGES ON order_java.*       TO 'order_svc'@'%';
GRANT ALL PRIVILEGES ON order_python.*     TO 'order_svc'@'%';
