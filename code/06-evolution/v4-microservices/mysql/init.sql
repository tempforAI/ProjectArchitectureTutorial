-- MySQL 第一次启动时执行。
-- 「每个服务有自己的数据库」：三个服务、两种语言，一共 6 个库。
-- 每个服务还有自己的账号，只能访问自己的库：订单服务的账号连库存库都连不上，想偷懒跨库 JOIN 也做不到。
-- （本地为了省资源放在同一个 MySQL 实例里；生产环境通常是不同的实例，甚至不同的数据库类型。）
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
