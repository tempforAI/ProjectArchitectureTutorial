package com.example.rdbmsdemo;

import java.util.List;
import java.util.Map;

/**
 * MySQL 和 PostgreSQL 各自的 SQL。同一个需求，两边写法不同的地方都放在这里，方便对照着看。
 * 内容和 Python 版的 app/sql.py 完全一样，只是参数占位符从 %s 换成了 JDBC 的 ?。
 */
public final class Sql {
    private Sql() {
    }

    static final int ORDERS_ROWS = 300_000;   // 订单表 30 万行：足够让「没有索引」的查询明显变慢
    static final int DOCS_ROWS = 50_000;      // 商品属性表 5 万行

    static final List<String> MYSQL_SETUP = List.of(
            "DROP TABLE IF EXISTS orders",
            "DROP TABLE IF EXISTS product",
            "DROP TABLE IF EXISTS product_doc",
            """
            CREATE TABLE orders (
                id         BIGINT PRIMARY KEY AUTO_INCREMENT,
                user_id    BIGINT        NOT NULL,
                status     VARCHAR(16)   NOT NULL,
                amount     DECIMAL(10,2) NOT NULL,
                created_at DATETIME      NOT NULL
            ) ENGINE=InnoDB""",
            """
            CREATE TABLE product (
                id      BIGINT PRIMARY KEY,
                name    VARCHAR(64) NOT NULL,
                stock   INT NOT NULL,
                version INT NOT NULL DEFAULT 0
            ) ENGINE=InnoDB""",
            // MySQL 的 JSON 列：可以存任意结构，但要给 JSON 里的字段建索引，需要「生成列」或「多值索引」
            """
            CREATE TABLE product_doc (
                id    BIGINT PRIMARY KEY,
                name  VARCHAR(64) NOT NULL,
                attrs JSON NOT NULL,
                brand VARCHAR(32) AS (attrs->>'$.brand') STORED
            ) ENGINE=InnoDB""",
            "SET SESSION cte_max_recursion_depth = 1000000",
            """
            INSERT INTO orders (user_id, status, amount, created_at)
            WITH RECURSIVE seq(n) AS (SELECT 1 UNION ALL SELECT n + 1 FROM seq WHERE n < %d)
            SELECT n %% 4999, ELT(1 + n %% 4, 'UNPAID', 'PAID', 'SHIPPED', 'DONE'), n %% 1000,
                   NOW() - INTERVAL n MINUTE
            FROM seq""".formatted(ORDERS_ROWS),
            "INSERT INTO product (id, name, stock, version) VALUES (1, '机械键盘', 100, 0)",
            """
            INSERT INTO product_doc (id, name, attrs)
            WITH RECURSIVE seq(n) AS (SELECT 1 UNION ALL SELECT n + 1 FROM seq WHERE n < %d)
            SELECT n, CONCAT('手机 ', n),
                   JSON_OBJECT(
                     'brand', ELT(1 + n %% 10, 'Apple', '华为', '小米', 'OPPO', 'vivo', '荣耀', '三星', '一加', '魅族', '真我'),
                     'storage', ELT(1 + n %% 3, 128, 256, 512),
                     'tags', IF(n %% 7 = 0, JSON_ARRAY('5G', 'NFC'), IF(n %% 3 = 0, JSON_ARRAY('5G'), JSON_ARRAY('快充'))))
            FROM seq""".formatted(DOCS_ROWS),
            "ANALYZE TABLE orders, product, product_doc");

    static final List<String> PG_SETUP = List.of(
            "DROP TABLE IF EXISTS orders",
            "DROP TABLE IF EXISTS product",
            "DROP TABLE IF EXISTS product_doc",
            """
            CREATE TABLE orders (
                id         BIGSERIAL PRIMARY KEY,
                user_id    BIGINT        NOT NULL,
                status     VARCHAR(16)   NOT NULL,
                amount     NUMERIC(10,2) NOT NULL,
                created_at TIMESTAMP     NOT NULL
            )""",
            """
            CREATE TABLE product (
                id      BIGINT PRIMARY KEY,
                name    VARCHAR(64) NOT NULL,
                stock   INT NOT NULL,
                version INT NOT NULL DEFAULT 0
            )""",
            // PostgreSQL 的 JSONB：二进制存储，一个 GIN 索引就能加速「包含」查询，不用为每个字段单独建索引
            """
            CREATE TABLE product_doc (
                id    BIGINT PRIMARY KEY,
                name  VARCHAR(64) NOT NULL,
                attrs JSONB NOT NULL
            )""",
            """
            INSERT INTO orders (user_id, status, amount, created_at)
            SELECT n %% 4999, (ARRAY['UNPAID', 'PAID', 'SHIPPED', 'DONE'])[1 + n %% 4], n %% 1000,
                   now() - n * interval '1 minute'
            FROM generate_series(1, %d) AS n""".formatted(ORDERS_ROWS),
            "INSERT INTO product (id, name, stock, version) VALUES (1, '机械键盘', 100, 0)",
            """
            INSERT INTO product_doc (id, name, attrs)
            SELECT n, '手机 ' || n,
                   jsonb_build_object(
                     'brand', (ARRAY['Apple', '华为', '小米', 'OPPO', 'vivo', '荣耀', '三星', '一加', '魅族', '真我'])[1 + n %% 10],
                     'storage', (ARRAY[128, 256, 512])[1 + n %% 3],
                     'tags', CASE WHEN n %% 7 = 0 THEN '["5G", "NFC"]'::jsonb
                                  WHEN n %% 3 = 0 THEN '["5G"]'::jsonb ELSE '["快充"]'::jsonb END)
            FROM generate_series(1, %d) AS n""".formatted(DOCS_ROWS),
            "ANALYZE orders, product, product_doc");

    // 「查某个用户某种状态的最近 10 个订单」：电商里「我的订单」页面最常见的查询
    static final String ORDER_QUERY =
            "SELECT id, amount, created_at FROM orders WHERE user_id = ? AND status = ? "
                    + "ORDER BY created_at DESC LIMIT 10";
    static final Map<String, String> EXPLAIN = Map.of("mysql", "EXPLAIN FORMAT=TREE ", "pg", "EXPLAIN ");
    // 联合索引的列顺序：先放等值条件（user_id、status），再放排序列（created_at）
    static final Map<String, String> DROP_INDEX = Map.of(
            "mysql", "DROP INDEX idx_user_status_time ON orders",
            "pg", "DROP INDEX IF EXISTS idx_user_status_time");
    static final String CREATE_INDEX = "CREATE INDEX idx_user_status_time ON orders (user_id, status, created_at)";
    static final Map<String, String> ANALYZE = Map.of("mysql", "ANALYZE TABLE orders", "pg", "ANALYZE orders");

    // JSON：查「华为品牌、并且带 5G 标签」的商品
    static final Map<String, List<String>> JSON_INDEX = Map.of(
            "mysql", List.of(
                    "CREATE INDEX idx_brand ON product_doc (brand)",
                    // 多值索引（MySQL 8.0.17+）：给 JSON 数组里的每个元素都建索引，配合 MEMBER OF 使用
                    "CREATE INDEX idx_tags ON product_doc ((CAST(attrs->'$.tags' AS CHAR(16) ARRAY)))"),
            "pg", List.of(
                    // GIN 索引：一个索引覆盖 JSONB 里所有的键和值，支持 @>（包含）查询
                    "CREATE INDEX idx_attrs ON product_doc USING GIN (attrs jsonb_path_ops)"));
    static final Map<String, List<String>> JSON_DROP = Map.of(
            "mysql", List.of("DROP INDEX idx_brand ON product_doc", "DROP INDEX idx_tags ON product_doc"),
            "pg", List.of("DROP INDEX IF EXISTS idx_attrs"));
    static final Map<String, String> JSON_QUERY = Map.of(
            "mysql", "SELECT COUNT(*) FROM product_doc WHERE brand = '华为' AND '5G' MEMBER OF (attrs->'$.tags')",
            "pg", "SELECT COUNT(*) FROM product_doc WHERE attrs @> '{\"brand\": \"华为\", \"tags\": [\"5G\"]}'");
}
