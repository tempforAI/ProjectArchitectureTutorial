-- MySQL 第一次启动时执行：给 Java 版和 Python 版各建一个库，互不干扰
CREATE DATABASE IF NOT EXISTS shop_java   DEFAULT CHARACTER SET utf8mb4;
CREATE DATABASE IF NOT EXISTS shop_python DEFAULT CHARACTER SET utf8mb4;
GRANT ALL PRIVILEGES ON shop_java.*   TO 'shop'@'%';
GRANT ALL PRIVILEGES ON shop_python.* TO 'shop'@'%';
FLUSH PRIVILEGES;
