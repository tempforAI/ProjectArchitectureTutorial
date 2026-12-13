# MySQL 与 PostgreSQL 实战范例（Java + Python）

对应正文：[第 4 章 4.4 MySQL 与 PostgreSQL](../../../chapters/04-tools/04-mysql-postgresql.md)

同一套接口，分别用 **Java（Spring Boot 3 + JDBC + HikariCP）** 和 **Python（FastAPI + PyMySQL / psycopg）** 实现。每个实验都在 **MySQL 8.4** 和 **PostgreSQL 17** 上各跑一遍，路径第一段就是数据库：`/mysql/...` 或 `/pg/...`。

| 演示点 | 接口 | 看什么 | Java 代码 | Python 代码 |
| --- | --- | --- | --- | --- |
| 建表造数据 | `POST /{db}/setup` | 订单 30 万行、商品属性 5 万行，两种数据库的 DDL 差异 | `Sql.java` | `sql.py` |
| 索引与执行计划 | `GET /{db}/index-demo` | 加联合索引前后的 `EXPLAIN` 和耗时 | `DemoService.indexDemo` | `main.py` 的 `index_demo` |
| 事务隔离级别 | `GET /{db}/isolation?level=READ COMMITTED` 或 `REPEATABLE READ` | 两个事务并发时读到什么；MySQL 和 PG 在可重复读下的不同 | `DemoService.isolation` | `main.py` 的 `isolation` |
| 并发扣库存 | `POST /{db}/stock-demo?mode=naive\|pessimistic\|optimistic\|atomic&buyers=200` | 200 人抢 100 件：朴素写法超卖，悲观锁、乐观锁、条件更新都正确 | `StockService.java` | `main.py` 的 `buy_*` |
| JSON 查询 | `GET /{db}/json-demo` | MySQL：JSON + 生成列 + 多值索引；PG：JSONB + GIN 索引 | `DemoService.jsonDemo` | `main.py` 的 `json_demo` |

## 一条命令启动

需要先安装 Docker。

```bash
docker compose up --build
```

看到两个应用都启动后：

- Java 版：http://localhost:8080
- Python 版：http://localhost:8000 （浏览器打开 http://localhost:8000/docs 可以直接点着试）
- MySQL：`localhost:3306`，PostgreSQL：`localhost:5432`，用户名、密码、库名都是 `shop`

## 一键体验所有效果

```bash
python scripts/demo.py                              # 测 Python 版，两个数据库都测
python scripts/demo.py http://localhost:8080        # 测 Java 版
python scripts/demo.py http://localhost:8000 pg     # 只测 PostgreSQL
```

> 两个版本连的是同一组数据库，**不要同时跑两个 demo**，它们会互相改库存。

实际运行的输出（Python 版，本机 Docker。Java 版结论完全一样；毫秒数和机器、JIT 预热有关，每次都不同，看数量级就好）：

```
目标服务：http://localhost:8000

================================================================
[MySQL] 0) 建表、造数据
================================================================
  orders 300000 行，product_doc 50000 行，用时 3.8 秒

================================================================
[MySQL] 1) 同一条查询，加联合索引前后
================================================================
  SELECT id, amount, created_at FROM orders WHERE user_id = 42 AND status = 'PAID' ORDER BY created_at DESC LIMIT 10
  没有索引：平均 90.81 ms，执行计划：
      -> Limit: 10 row(s)
          -> Sort: orders.created_at DESC, limit input to 10 row(s) per chunk
              -> Filter: ((orders.`status` = 'PAID') and (orders.user_id = 42))
                  -> Table scan on orders
  建了 (user_id, status, created_at) 联合索引：平均 0.58 ms，执行计划：
      -> Limit: 10 row(s)
          -> Index lookup on orders using idx_user_status_time (user_id=42, status='PAID') (reverse)
  快了大约 156.6 倍

================================================================
[MySQL] 2) 隔离级别：A 事务读的过程中，B 改了库存
================================================================
  --- READ COMMITTED ---
    A 开启事务（READ COMMITTED），第一次读库存：100
    B 把库存减 10 并提交
    A 第二次读库存：90
    A 执行 UPDATE stock = stock - 1：成功，A 再读库存：89
    A 提交
    最终库存：89
  --- REPEATABLE READ ---
    A 开启事务（REPEATABLE READ），第一次读库存：100
    B 把库存减 10 并提交
    A 第二次读库存：100
    A 执行 UPDATE stock = stock - 1：成功，A 再读库存：89
    A 提交
    最终库存：89

================================================================
[MySQL] 3) 200 人同时抢 100 件库存
================================================================
  朴素写法（先查再写新值）   卖出 200  剩余  87  重试     0    249 ms  出错！卖出 200 件，库存却只少了 13
  悲观锁 FOR UPDATE          卖出 100  剩余   0  重试     0    580 ms  正确
  乐观锁 version             卖出 100  剩余   0  重试  1539   1338 ms  正确
  条件更新 stock > 0         卖出 100  剩余   0  重试     0    155 ms  正确

================================================================
[MySQL] 4) JSON 查询：华为品牌并且带 5G 标签
================================================================
  SELECT COUNT(*) FROM product_doc WHERE brand = '华为' AND '5G' MEMBER OF (attrs->'$.tags')
  命中 2142 条。建的索引：
      CREATE INDEX idx_brand ON product_doc (brand)
      CREATE INDEX idx_tags ON product_doc ((CAST(attrs->'$.tags' AS CHAR(16) ARRAY)))
  没有索引：平均 27.12 ms，执行计划：
      -> Aggregate: count(0)
          -> Filter: ((product_doc.brand = '华为') and <cache>('5G') member of (json_extract(product_doc.attrs,'$.tags')))
              -> Table scan on product_doc
  有索引：平均 16.7 ms，执行计划：
      -> Aggregate: count(0)
          -> Filter: json'"5G"' member of (cast(json_extract(attrs,_utf8mb4'$.tags') as char(16) array))
              -> Index lookup on product_doc using idx_brand (brand='华为')


================================================================
[PostgreSQL] 0) 建表、造数据
================================================================
  orders 300000 行，product_doc 50000 行，用时 2.9 秒

================================================================
[PostgreSQL] 1) 同一条查询，加联合索引前后
================================================================
  SELECT id, amount, created_at FROM orders WHERE user_id = 42 AND status = 'PAID' ORDER BY created_at DESC LIMIT 10
  没有索引：平均 40.11 ms，执行计划：
      Limit
        ->  Gather Merge
              Workers Planned: 1
              ->  Sort
                    Sort Key: created_at DESC
                    ->  Parallel Seq Scan on orders
                          Filter: ((user_id = 42) AND ((status)::text = 'PAID'::text))
  建了 (user_id, status, created_at) 联合索引：平均 2.06 ms，执行计划：
      Limit
        ->  Index Scan Backward using idx_user_status_time on orders
              Index Cond: ((user_id = 42) AND ((status)::text = 'PAID'::text))
  快了大约 19.5 倍

================================================================
[PostgreSQL] 2) 隔离级别：A 事务读的过程中，B 改了库存
================================================================
  --- READ COMMITTED ---
    A 开启事务（READ COMMITTED），第一次读库存：100
    B 把库存减 10 并提交
    A 第二次读库存：90
    A 执行 UPDATE stock = stock - 1：成功，A 再读库存：89
    A 提交
    最终库存：89
  --- REPEATABLE READ ---
    A 开启事务（REPEATABLE READ），第一次读库存：100
    B 把库存减 10 并提交
    A 第二次读库存：100
    A 执行 UPDATE stock = stock - 1：失败，could not serialize access due to concurrent update
    A 回滚（业务代码应该捕获这个错误并重试整个事务）
    最终库存：90

================================================================
[PostgreSQL] 3) 200 人同时抢 100 件库存
================================================================
  朴素写法（先查再写新值）   卖出 200  剩余  88  重试     0    434 ms  出错！卖出 200 件，库存却只少了 12
  悲观锁 FOR UPDATE          卖出 100  剩余   0  重试     0   1005 ms  正确
  乐观锁 version             卖出 100  剩余   0  重试  1483   1256 ms  正确
  条件更新 stock > 0         卖出 100  剩余   0  重试     0    207 ms  正确

================================================================
[PostgreSQL] 4) JSON 查询：华为品牌并且带 5G 标签
================================================================
  SELECT COUNT(*) FROM product_doc WHERE attrs @> '{"brand": "华为", "tags": ["5G"]}'
  命中 2142 条。建的索引：
      CREATE INDEX idx_attrs ON product_doc USING GIN (attrs jsonb_path_ops)
  没有索引：平均 28.5 ms，执行计划：
      Aggregate
        ->  Seq Scan on product_doc
              Filter: (attrs @> '{"tags": ["5G"], "brand": "华为"}'::jsonb)
  有索引：平均 2.5 ms，执行计划：
      Aggregate
        ->  Bitmap Heap Scan on product_doc
              Recheck Cond: (attrs @> '{"tags": ["5G"], "brand": "华为"}'::jsonb)
              ->  Bitmap Index Scan on idx_attrs
                    Index Cond: (attrs @> '{"tags": ["5G"], "brand": "华为"}'::jsonb)
```

几个要点：

- **索引**：同一条查询从几十毫秒降到不到 1 毫秒。注意执行计划里的 `Sort` 也消失了，因为索引本身已经按 `created_at` 排好序。
- **隔离级别**：可重复读下，A 第二次读都还是 100（快照）。但 A 去 `UPDATE` 时，MySQL 基于最新值 90 减 1 得到 89，**不报错**；PostgreSQL **直接报错**让你重试整个事务。
- **扣库存**：朴素写法「卖出 200 件，库存只少了十几件」。乐观锁在冲突激烈时重试上千次，条件更新又快又对。
- **JSON**：PostgreSQL 一个 GIN 索引同时覆盖品牌和标签；MySQL 的优化器只用了品牌的索引，标签还要逐行过滤。

## 手动试一试

```bash
# 只看乐观锁，买家改成 50 人（冲突少了，重试次数会少很多）
curl -X POST "http://localhost:8000/pg/stock-demo?mode=optimistic&buyers=50"

# 进入数据库自己 EXPLAIN
docker compose exec mysql mysql -ushop -pshop shop
docker compose exec postgres psql -U shop shop
```

进去之后可以试试：

```sql
-- 只按 status 查，联合索引用不上（不满足最左前缀）
EXPLAIN SELECT * FROM orders WHERE status = 'PAID' LIMIT 10;
-- 在索引列上套函数，索引失效（MySQL）
EXPLAIN FORMAT=TREE SELECT * FROM orders WHERE user_id + 0 = 42;
-- PostgreSQL：EXPLAIN ANALYZE 会真的执行，告诉你实际耗时
EXPLAIN ANALYZE SELECT * FROM orders WHERE user_id = 42 ORDER BY created_at DESC LIMIT 10;
```

## 不用 Docker 运行应用

先只启动数据库（`docker compose up mysql postgres`），然后：

```bash
# Python（3.10+）
cd python
pip install -r requirements.txt
uvicorn app.main:app --port 8000

# Java（JDK 17+，Maven 3.9）
cd java
mvn spring-boot:run
```

环境变量：

- Java：`MYSQL_HOST`、`MYSQL_PORT`、`PG_HOST`、`PG_PORT`、`PORT`（应用端口，默认 8080）
- Python：`MYSQL_HOST`、`MYSQL_PORT`、`MYSQL_USER`、`MYSQL_PASSWORD`、`MYSQL_DB`、`PG_DSN`（如 `host=localhost port=5432 user=shop password=shop dbname=shop`）

两个应用连接数据库都是「用到才连」，只启动其中一个数据库也能跑，只测那一个就行。

## 目录结构

```
rdbms/
├── docker-compose.yml          # MySQL + PostgreSQL + Java 版 + Python 版
├── scripts/demo.py             # 一键体验脚本
├── java/                       # Spring Boot 3 + JDBC
│   └── src/main/java/com/example/rdbmsdemo/
│       ├── Databases.java      # 两个 HikariCP 连接池（MySQL、PG），懒连接
│       ├── Sql.java            # 两种数据库各自的 SQL，对照着看
│       ├── Jdbc.java           # 几个 JDBC 小工具
│       ├── DemoService.java    # 建表、索引、隔离级别、JSON
│       ├── StockService.java   # 四种扣库存写法
│       └── ApiController.java  # 所有 HTTP 接口
└── python/                     # FastAPI + PyMySQL + psycopg 3
    └── app/
        ├── sql.py              # 两种数据库各自的 SQL
        └── main.py             # 所有实验和接口
```

## 读写分离和分库分表呢？

正文 4.4.6 用文字和 ShardingSphere 配置示意讲了它们的时机和做法。真要动手，至少需要一主两从或两个分片库，为了让这个例子保持「一条命令、两个数据库」，没有放进 docker-compose。
