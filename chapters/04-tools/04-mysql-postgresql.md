# 4.4 MySQL 与 PostgreSQL：关系型数据库的选择

> 📺 配套视频：[videos/ch04-04-mysql-postgresql.mp4](../../videos/ch04-04-mysql-postgresql.mp4) ｜ 💻 代码：[code/04-tools/rdbms](../../code/04-tools/rdbms/)（Java 和 Python 各一份，`docker compose up --build` 一条命令启动）

前面三节讲的 Redis、Kafka、RabbitMQ，都是「加在数据库旁边」的工具。这一节回到最核心的东西：**数据库本身**。

几乎每个后端项目都从一个关系型数据库开始，大多数项目到最后也离不开它。订单、库存、支付、用户，这些「错一分钱都不行」的数据，最终都落在 MySQL 或 PostgreSQL 里。所以这一节不讲「要不要用」，而是讲三件更实际的事：**怎么用对**（索引、事务、锁），**两个怎么选**，以及**一个库扛不住了怎么办**（读写分离、分库分表、分布式数据库）。

学完这一节，你应该能回答：

1. 为什么加一个索引，查询能快 100 倍？执行计划怎么看？联合索引的列顺序怎么定？
2. 四种事务隔离级别有什么区别？MySQL 和 PostgreSQL 在「可重复读」下表现有什么不同？
3. 200 个人同时抢 100 件库存，怎么写才不会超卖？悲观锁、乐观锁、条件更新各适合什么场景？
4. MySQL 的 JSON 列和 PostgreSQL 的 JSONB 有什么区别？
5. **什么时候该做读写分离、分库分表？什么时候根本不需要？** ShardingSphere 是干什么的？
6. MySQL、PostgreSQL、TiDB 怎么选？

---

## 4.4.1 一句话认识它们：饭馆的「总账房」

继续用饭馆打比方。前面讲过，Redis 是**备餐台**（快但放不下多少，断电就没），Kafka 是**流水账本**，RabbitMQ 是**分拣员**。

**关系型数据库是饭馆的总账房**。库存还剩几斤肉、哪桌付了多少钱、哪个会员有多少积分，最后都以这里的账为准。账房有几个特点：

- **账本是一张张表格**：库存表、订单表、会员表，每张表的列是固定的（表结构），每一行是一条记录。
- **有目录（索引）**：账本几十万页，要查「42 号会员的已付款订单」，没有目录就得一页页翻（**全表扫描**）；有了按「会员号 → 状态 → 日期」排好的目录，直接翻到那几页。
- **记账要么全记，要么全不记（事务）**：顾客付款，要同时「订单改成已付」「库存减一」「积分加十」。记到一半停电了，三笔都不算，不会出现「钱收了库存没扣」。
- **很多伙计同时记账也不乱（并发控制）**：两个服务员同时卖最后一份红烧肉，账房保证只有一个能卖成功。

MySQL 和 PostgreSQL 都是这样的总账房，但风格不同：

- **MySQL 像连锁快餐店的账房**：流程标准化，人人会用，招人容易，配套工具（备份、迁移、监控、分库分表中间件）最多。国内互联网公司用得最多。
- **PostgreSQL 像什么菜都能做的大酒楼账房**：功能更全。JSON 文档、地理位置、全文搜索、复杂报表（窗口函数、CTE）、各种扩展插件，都能在一个库里搞定。SQL 标准支持得更严格。

还有第三位，**TiDB**：像一家开了很多分店、但账本自动同步的连锁账房。它对外说 MySQL 的「方言」，但数据自动分散在很多台机器上，一个库装不下了也不用自己拆。代价是更复杂、更贵，小数据量时反而更慢。

---

## 4.4.2 三者的定位，先看一张表

| | MySQL（InnoDB） | PostgreSQL | TiDB |
| --- | --- | --- | --- |
| 一句话 | 最流行的开源关系型数据库 | 功能最全的开源关系型数据库 | 兼容 MySQL 协议的分布式数据库 |
| 架构 | 单机，主从复制 | 单机，主从复制 | 分布式：计算层 + 存储层（多副本） |
| 数据量舒适区 | 单表千万到几亿行，单库几 TB 以内 | 同左 | 几 TB 到几百 TB |
| 写入扩展 | 靠分库分表（应用或中间件来做） | 同左（或 Citus 扩展） | **自动**，加机器就行 |
| SQL 能力 | 够用，8.0 后有窗口函数、CTE | **最强**：窗口函数、CTE、物化视图、自定义类型、丰富的索引类型 | 接近 MySQL，部分特性不支持 |
| JSON | JSON 列，靠生成列 / 多值索引加速 | **JSONB + GIN 索引**，查询能力强 | JSON 列 |
| 扩展生态 | 较少 | **极丰富**：PostGIS（地理）、pgvector（向量）、TimescaleDB（时序）等 | 较少 |
| 默认隔离级别 | 可重复读 | 读已提交 | 可重复读（快照隔离） |
| 运维 / 招人 | **最容易**，资料最多 | 较容易，国内资料比 MySQL 少一些 | 需要专门学习，组件多 |
| 云服务 | 各家云都有 RDS、Aurora、PolarDB 等 | 各家云都有，Aurora、PolarDB 也兼容 | TiDB Cloud，或自建 |

几个数字帮你建立量级感（普通云服务器、SSD、写法正确的前提下）：

- 单机 MySQL / PostgreSQL，**简单的主键查询每秒几万次**，带索引的普通查询每秒几千到上万次，写入每秒几千次。
- 单表**几千万行**，只要索引建对，查询依然是毫秒级。
- 绝大多数公司的业务库，**一台主库 + 一两台从库**就够用很多年。

这几个数字的意思是：**单库的能力远比很多人想象的大**。大部分「数据库扛不住了」，真实原因是缺索引、SQL 写得差、事务太长，而不是真的到了单机极限。

---

## 4.4.3 核心概念

### 索引：账本的目录

MySQL 的 InnoDB 和 PostgreSQL 默认的索引都是 **B+ 树**（PostgreSQL 叫 B-tree，结构类似）。你可以把它想成一本按顺序排好的目录：

```mermaid
flowchart TD
    R["根节点<br/>user_id: 1000 | 3000"] --> A["user_id < 1000"]
    R --> B["1000 ~ 3000"]
    R --> C["≥ 3000"]
    A --> L1["叶子：(42, PAID, 12-01) → 行位置<br/>(42, PAID, 11-30) → 行位置 …"]
    B --> L2["叶子：…"]
    C --> L3["叶子：…"]
```

- 树只有三四层，几千万行的表，从根走到叶子只要读三四个页，所以快。
- 叶子节点是**按索引列排好序**的，所以范围查询和排序也能直接用。

几个必须懂的概念：

| 概念 | 意思 | 例子 |
| --- | --- | --- |
| **主键索引** | MySQL 里，数据就按主键顺序存在 B+ 树的叶子上（**聚簇索引**）。PostgreSQL 的数据存在单独的「堆」里，主键索引也只是一个普通索引 | `id` |
| **二级索引** | 其他列上的索引。叶子存的是「索引列 + 主键」（MySQL）或「索引列 + 行位置」（PostgreSQL） | `idx_user_status_time` |
| **回表** | 通过二级索引找到主键后，再回主键索引（或堆）取完整的行 | 查 `amount` 但索引里没有 `amount` |
| **覆盖索引** | 要查的列全在索引里，不用回表 | `SELECT user_id, status FROM ...` |
| **联合索引** | 多列一起建的索引，按「第一列 → 第二列 → 第三列」排序 | `(user_id, status, created_at)` |
| **最左前缀** | 联合索引只能从最左边的列开始用。`(a, b, c)` 能加速 `a`、`a + b`、`a + b + c`，不能加速只有 `b` 的查询 | `WHERE status = 'PAID'` 用不上上面的索引 |

**联合索引的列顺序怎么定**，记住一个口诀：**先等值，再范围或排序**。

「我的订单」页面查询是 `WHERE user_id = ? AND status = ? ORDER BY created_at DESC LIMIT 10`。`user_id` 和 `status` 是等值条件，放前面；`created_at` 用来排序，放最后。这样在索引里找到 `(42, PAID)` 这一段，它们已经按时间排好了，倒着取 10 条就结束，连排序都省了。

### 执行计划：数据库打算怎么查

在 SQL 前面加 `EXPLAIN`，数据库会告诉你它**打算**怎么执行。加 `EXPLAIN ANALYZE` 会真的执行一遍，告诉你**实际**花了多少时间。

看执行计划，新手先盯住这几个关键词就够了：

| 说明 | MySQL（`EXPLAIN FORMAT=TREE`） | PostgreSQL（`EXPLAIN`） |
| --- | --- | --- |
| 全表扫描，大表上要警惕 | `Table scan on orders` | `Seq Scan on orders` |
| 用了索引 | `Index lookup on ... using idx_xxx` / `Index range scan` | `Index Scan using idx_xxx` |
| 只用索引，没回表 | `Covering index lookup` | `Index Only Scan` |
| 先用索引找出一批行位置，再批量取 | | `Bitmap Index Scan` + `Bitmap Heap Scan` |
| 额外排序，数据多时慢 | `Sort` | `Sort` |

MySQL 还有传统的表格格式 `EXPLAIN`，重点看 `type` 列（`ALL` 是全表扫描，`ref` / `range` / `const` 是用了索引）、`key` 列（用了哪个索引）、`rows` 列（估计扫多少行）和 `Extra` 列（`Using filesort` 表示额外排序，`Using index` 表示覆盖索引）。

### 事务和隔离级别

事务的四个特性叫 **ACID**：原子性（要么全成要么全不成）、一致性、隔离性（多个事务互不干扰）、持久性（提交了就不会丢）。其中最容易踩坑的是**隔离性**：两个事务同时跑，一个能看到另一个多少东西？

SQL 标准定义了四个隔离级别，用来防止三种「怪现象」：

| 隔离级别 | 脏读<br/>读到别人**没提交**的数据 | 不可重复读<br/>同一事务里两次读，**值变了** | 幻读<br/>同一事务里两次查，**多出了行** | 谁默认用 |
| --- | --- | --- | --- | --- |
| 读未提交 READ UNCOMMITTED | 会 | 会 | 会 | 几乎没人用 |
| 读已提交 READ COMMITTED | 不会 | 会 | 会 | **PostgreSQL**、Oracle、SQL Server |
| 可重复读 REPEATABLE READ | 不会 | 不会 | 标准里会；MySQL 和 PostgreSQL 实际上基本不会 | **MySQL** |
| 串行化 SERIALIZABLE | 不会 | 不会 | 不会 | 很少用，性能差 |

两个数据库都用 **MVCC（多版本并发控制）** 实现隔离：改一行数据时不直接覆盖，而是留下旧版本。每个事务按自己的「快照」去看数据，读和写互不阻塞。区别在于旧版本放哪：

- **MySQL** 把旧版本放在 **undo log** 里，行上只留最新版本和一个指向 undo 的指针。
- **PostgreSQL** 直接在表里再写一行新版本，旧版本留在原地，等 **VACUUM**（自动清理进程）回收。所以 PostgreSQL 频繁更新的表会「膨胀」，要关注 autovacuum。

**最关键的区别在「可重复读」下并发改同一行**，这也是例子第 2 步要演示的：

- **MySQL**：普通 `SELECT` 读快照（**快照读**），但 `UPDATE`、`SELECT ... FOR UPDATE` 读的是**最新提交的值**（**当前读**）。所以事务里你 `SELECT` 看到 100，执行 `UPDATE stock = stock - 1` 后再看，变成了 89（别人减的 10 也算进来了）。不报错，但「看到的」和「改的」不是同一个版本，容易让人糊涂。
- **PostgreSQL**：发现你要改的行在你的快照之后被别人改过，**直接报错** `could not serialize access due to concurrent update`（错误码 40001），要求你**整个事务重试**。更严格，但业务代码必须写重试。

### 锁

- **行锁**：`UPDATE` 和 `SELECT ... FOR UPDATE` 会锁住涉及的行，别的事务要改同一行就得等，直到你提交或回滚。
- **MySQL 的间隙锁**：可重复读下，`FOR UPDATE` 按范围查询时，还会锁住「行与行之间的空隙」，防止别人插入（防幻读）。副作用是锁的范围比你想象的大，更容易死锁。
- **死锁**：A 锁了行 1 等行 2，B 锁了行 2 等行 1。数据库会自动检测，杀掉其中一个事务。应对办法：**所有地方按相同顺序加锁**（比如按商品 ID 从小到大），事务尽量短，被杀的事务重试。

---

## 4.4.4 什么时候选 MySQL，什么时候选 PostgreSQL，什么时候不用折腾

关系型数据库几乎不存在「要不要引入」的问题，业务数据默认就该放这里。真正要判断的是三件事：**选哪个**、**要不要往里加别的东西**（读写分离、分库分表、换分布式数据库）、**是不是该把某类数据交给别的工具**（Redis、ES、MongoDB）。

### 选 MySQL 的信号

- 团队、公司**已经在用 MySQL**，有现成的运维、监控、备份体系。这一条最重要。
- 典型互联网业务：订单、用户、商品，主要是**主键或简单索引查询**，读多写少。
- 以后很可能要分库分表，想用最成熟的中间件和经验（ShardingSphere、Vitess、各大厂的分享）。
- 想以后平滑迁到 TiDB、PolarDB、OceanBase 这类兼容 MySQL 的分布式数据库。

### 选 PostgreSQL 的信号

- 查询**复杂**：大量多表 JOIN、子查询、报表、窗口函数。PostgreSQL 的优化器更强。
- 有**半结构化数据**（商品属性、配置、事件），想在一个库里既有关系表又有灵活的 JSON，并且要按 JSON 里的字段查询（JSONB + GIN）。
- 需要**地理位置**（PostGIS：附近的门店、配送范围）、**向量检索**（pgvector：商品相似推荐、AI 应用）、**时序数据**（TimescaleDB）。
- 对数据正确性要求极高，喜欢更严格的类型检查和约束（比如 MySQL 某些模式下会把非法日期、超长字符串「宽容地」截断，PostgreSQL 一律报错）。
- 新项目、团队没有包袱。

### 什么时候不用折腾（单库就够了）

| 你以为的问题 | 先做这些，大概率就解决了 |
| --- | --- |
| 查询慢 | 看执行计划，**加对索引**，改掉 `SELECT *`、深分页、在索引列上套函数 |
| 数据库 CPU 高 | 找出慢查询日志里**最耗时的前 10 条** SQL 优化掉；热点数据加 Redis 缓存 |
| 表太大（几千万行） | 千万级完全没问题。历史数据（一年前的订单）**归档**到历史表或数仓 |
| 连接数打满 | 检查连接池配置、慢 SQL、长事务。PostgreSQL 加 **PgBouncer** |
| 写入慢 | 批量写入，去掉没用的索引，事务别太大也别太碎 |

**结论：在单库被真正优化过、并且监控数据证明确实到了瓶颈之前，不要做读写分离和分库分表。** 它们带来的复杂度（数据延迟、跨库查询、分布式事务、扩容迁移）远比你想象的大。后面 4.4.6 会详细讲它们的时机。

### 一个快速判断

```mermaid
flowchart TD
    A[新项目要选关系型数据库] --> B{公司 / 团队已经有<br/>成熟的 MySQL 或 PG 体系？}
    B -- 有 --> C[跟着用，别另起炉灶]
    B -- 没有 --> D{需要 GIS、向量、<br/>复杂 JSON 查询、复杂报表？}
    D -- 是 --> E[PostgreSQL]
    D -- 否 --> F{预计一两年内单库就装不下？<br/>几 TB 以上、写入每秒上万}
    F -- 是 --> G[TiDB 等分布式数据库<br/>或 MySQL + 分库分表]
    F -- 否 --> H[MySQL 或 PostgreSQL 都行<br/>选团队更熟的那个]
```

---

## 4.4.5 完整例子：索引、隔离级别、扣库存、JSON

完整代码在 [code/04-tools/rdbms](../../code/04-tools/rdbms/)。Java 版用 Spring Boot + JDBC（HikariCP 连接池），Python 版用 FastAPI + PyMySQL / psycopg。两边接口完全一样，**同一个实验在 MySQL 和 PostgreSQL 上各跑一遍**，路径第一段就是数据库名：

| 接口 | 做什么 |
| --- | --- |
| `POST /{db}/setup` | 建表、造数据：订单 30 万行，商品属性 5 万行 |
| `GET /{db}/index-demo` | 同一条查询，加索引前后的执行计划和耗时 |
| `GET /{db}/isolation?level=...` | 隔离级别实验 |
| `POST /{db}/stock-demo?mode=...` | 200 人同时抢 100 件库存，四种写法 |
| `GET /{db}/json-demo` | JSON 查询，MySQL 和 PostgreSQL 两种做法 |

`{db}` 是 `mysql` 或 `pg`。启动后运行 `python scripts/demo.py` 就能看到下面所有结果。

需求是一个小电商：

1. 「我的订单」页面：查某个用户某种状态的最近 10 个订单，要快。
2. 秒杀：一款机械键盘库存 100 件，200 人同时抢，**不能超卖，也不能少卖**。
3. 商品属性：手机有品牌、内存、标签（5G、NFC），不同品类属性完全不同，要能按属性筛选。

### 第 1 步：同一条查询，加索引前后

两个数据库各造 30 万条订单，然后查 42 号用户已付款的最近 10 个订单：

```sql
SELECT id, amount, created_at FROM orders
WHERE user_id = 42 AND status = 'PAID'
ORDER BY created_at DESC LIMIT 10;
```

Python 版的核心逻辑（Java 版一模一样）：

```python
@app.get("/{db}/index-demo")
def index_demo(db: DB) -> dict:
    q, params = sql.ORDER_QUERY[db], (42, "PAID")
    with connect(db) as conn:
        run(conn, sql.DROP_INDEX[db])          # 先确保没有索引
        before = {"plan": clean_plan(run(conn, sql.EXPLAIN[db] + q, params)[0]),
                  "avgMs": timed(conn, q, params)}
        run(conn, sql.CREATE_INDEX)            # (user_id, status, created_at)
        run(conn, sql.ANALYZE[db])             # 更新统计信息
        after = {"plan": clean_plan(run(conn, sql.EXPLAIN[db] + q, params)[0]),
                 "avgMs": timed(conn, q, params)}
```

实际跑出来（Python 版，本机 Docker，每次跑 20 遍取平均）：

```
[MySQL] 没有索引：平均 90.81 ms
      -> Limit: 10 row(s)
          -> Sort: orders.created_at DESC, limit input to 10 row(s) per chunk
              -> Filter: ((orders.`status` = 'PAID') and (orders.user_id = 42))
                  -> Table scan on orders
[MySQL] 建了联合索引：平均 0.58 ms
      -> Limit: 10 row(s)
          -> Index lookup on orders using idx_user_status_time (user_id=42, status='PAID') (reverse)

[PostgreSQL] 没有索引：平均 40.11 ms
      Limit -> Gather Merge -> Sort -> Parallel Seq Scan on orders
[PostgreSQL] 建了联合索引：平均 2.06 ms
      Limit
        ->  Index Scan Backward using idx_user_status_time on orders
              Index Cond: ((user_id = 42) AND ((status)::text = 'PAID'::text))
```

怎么读：

- **没索引**：MySQL 是 `Table scan`（全表扫描 30 万行），再 `Sort` 排序。PostgreSQL 是 `Seq Scan`，它还聪明地开了并行（`Parallel`、`Gather Merge`），但本质还是全扫。
- **有索引**：MySQL 的 `Index lookup ... (reverse)`、PostgreSQL 的 `Index Scan Backward`，意思都是「在索引里找到 (42, PAID) 这一段，**倒着**读 10 条」。注意**排序步骤没了**，因为索引本身已经按 `created_at` 排好了。
- 快了**几十到上百倍**（这台机器上 MySQL 150 多倍，PostgreSQL 20 倍左右，每次跑数字都会有波动）。表越大，差距越大：全表扫描的时间随行数线性增长，索引查找几乎不变。

> 想一想：如果索引建成 `(created_at, user_id, status)` 会怎样？按最左前缀，`WHERE user_id = 42` 用不上它（第一列是时间）。数据库可能会选择「按时间倒序扫索引，一行行检查是不是 42 号用户」，对这个用户来说可能要扫很多行。**列顺序比「有没有索引」更重要。**

### 第 2 步：隔离级别，MySQL 和 PostgreSQL 不一样的地方

实验设计：库存先设成 100。

1. 事务 A 开启，读库存。
2. 事务 B（自动提交）把库存减 10。
3. A 再读一次库存。
4. A 执行 `UPDATE product SET stock = stock - 1`，再读一次，然后提交。

Java 版用标准的 JDBC 接口设置隔离级别：

```java
a.setTransactionIsolation(Connection.TRANSACTION_REPEATABLE_READ);
a.setAutoCommit(false);                                    // 开启事务
steps.add("A 第一次读库存：" + Jdbc.stockOf(a));
Jdbc.update(b, "UPDATE product SET stock = stock - 10 WHERE id = 1");  // B 自动提交
steps.add("A 第二次读库存：" + Jdbc.stockOf(a));
try {
    Jdbc.update(a, "UPDATE product SET stock = stock - 1 WHERE id = 1");
    steps.add("A 更新成功，再读库存：" + Jdbc.stockOf(a));
    a.commit();
} catch (SQLException e) {
    steps.add("A 更新失败：" + e.getMessage());
    a.rollback();                                          // 业务上应该重试整个事务
}
```

结果（Java 和 Python 一致）：

| | A 第一次读 | A 第二次读 | A 执行 UPDATE | 最终库存 |
| --- | --- | --- | --- | --- |
| MySQL 读已提交 | 100 | **90**（看到了 B 的修改） | 成功，A 再读 89 | 89 |
| PostgreSQL 读已提交 | 100 | **90** | 成功，A 再读 89 | 89 |
| MySQL 可重复读 | 100 | **100**（快照，看不到 B） | 成功，A 再读 **89** | 89 |
| PostgreSQL 可重复读 | 100 | **100** | **失败**：could not serialize access due to concurrent update | 90（A 回滚了） |

重点看最后两行：

- **MySQL 可重复读**：`SELECT` 读快照看到 100，但 `UPDATE` 是「当前读」，基于最新的 90 减 1 得到 89。数据是对的（B 的扣减没丢），但如果你的代码是「先 SELECT 看到 100，在程序里算出 99，再 UPDATE stock = 99」，那就把 B 的扣减覆盖掉了。这就是下一步的「朴素写法」为什么会出错。
- **PostgreSQL 可重复读**：直接拒绝，让你重试。更安全，但**你必须写重试代码**。用 PostgreSQL 时如果把隔离级别调高，一定要处理 40001 错误。

**实际建议**：大部分业务用数据库默认的隔离级别就好（MySQL 可重复读，PostgreSQL 读已提交）。**不要指望隔离级别帮你解决并发扣减**，那是下一步的锁和条件更新干的事。

### 第 3 步：200 人抢 100 件库存

这是面试和实际工作里都最常见的问题。我们用 20 个线程模拟 200 个买家，每人买一件。每种写法在「读库存」和「写回」之间都模拟了 2 毫秒的业务处理（算优惠、校验用户等），让并发问题更容易暴露。

**写法一：朴素写法（错的）**

```python
stock = stock_of(conn)                    # SELECT stock ...
if stock <= 0:
    return "sold_out"
time.sleep(THINK_SECONDS)                 # 业务处理
run(conn, "UPDATE product SET stock = %s WHERE id = 1", (stock - 1,))
```

问题在于「读」和「写」之间有空隙：两个人同时读到 50，都写回 49，卖了两件只扣了一件。这叫**丢失更新**。

**写法二：悲观锁 `SELECT ... FOR UPDATE`**

```java
conn.setAutoCommit(false);
int stock = (int) Jdbc.scalar(conn, "SELECT stock FROM product WHERE id = 1 FOR UPDATE");
if (stock <= 0) { conn.commit(); return new Outcome("sold_out", 0); }
think();
Jdbc.update(conn, "UPDATE product SET stock = stock - 1 WHERE id = 1");
conn.commit();                            // 提交时才释放行锁
```

「悲观」是指：我假设一定有人跟我抢，所以读的时候就把这一行锁住，别人只能排队。正确，但所有人串行排队，锁持有的时间越长，越慢。

**写法三：乐观锁（版本号）**

```java
List<Object> row = Jdbc.query(conn, "SELECT stock, version FROM product WHERE id = 1").get(0);
// ... 判断库存、业务处理
int n = Jdbc.update(conn, "UPDATE product SET stock = stock - 1, version = version + 1 "
        + "WHERE id = 1 AND version = ?", version);
if (n == 1) return new Outcome("sold", retries);   // 成功
retries++;                                          // 0 行：版本变了，有人抢先，重读重试
```

「乐观」是指：我假设一般没人跟我抢，不加锁，更新的时候检查一下版本号还是不是我读到的那个。是就成功，不是就说明被别人改过了，重来。

**写法四：条件更新（一条 SQL）**

```python
_, n = run(conn, "UPDATE product SET stock = stock - 1 WHERE id = 1 AND stock > 0")
return "sold" if n == 1 else "sold_out"
```

把「判断库存够不够」和「扣减」合成一条 SQL，数据库内部保证原子执行。返回影响 1 行就是买到了，0 行就是卖完了。

实际结果（PostgreSQL，Python 版。MySQL 和 Java 版结论完全一样，毫秒数会有出入）：

```
朴素写法（先查再写新值）   卖出 200  剩余  88  重试     0    434 ms  出错！卖出 200 件，库存却只少了 12
悲观锁 FOR UPDATE          卖出 100  剩余   0  重试     0   1005 ms  正确
乐观锁 version             卖出 100  剩余   0  重试  1483   1256 ms  正确
条件更新 stock > 0         卖出 100  剩余   0  重试     0    207 ms  正确
```

朴素写法错得离谱：**卖出了 200 件，库存只少了 12**。仓库里只有 100 件货，却卖出去 200 件（超卖 100 件），账上还显示剩 88 件，后面的人还能接着买。

三种正确写法怎么选：

| 写法 | 优点 | 缺点 | 适合 |
| --- | --- | --- | --- |
| **条件更新** | 最快、最简单，一条 SQL | 只能表达简单的条件 | **扣库存、扣余额、扣次数**这类「减一个数，不能减成负的」场景，首选 |
| **悲观锁** | 读到的数据在提交前不会变，逻辑好写 | 串行，锁时间长就慢，要注意死锁 | 读出来之后要做**复杂判断**再写，并且冲突很频繁 |
| **乐观锁** | 不加锁，冲突少时很快 | 冲突多时**大量重试**（上面 200 人重试了 1483 次） | 冲突**很少**的场景：比如编辑商品信息、修改个人资料，防止两个人同时编辑互相覆盖 |

真正的秒杀（几万人抢几百件）还会把库存放到 Redis 里预扣（见 [4.1 Redis](./01-redis.md)），用消息队列削峰（见 [4.2 Kafka](./02-kafka.md)），数据库只做最后的条件更新兜底。

### 第 4 步：JSON，MySQL 的 JSON 列 vs PostgreSQL 的 JSONB

手机的属性是 `{"brand": "华为", "storage": 256, "tags": ["5G", "NFC"]}`，衣服的属性是尺码、颜色、面料。每加一个品类就加一批列不现实，所以把属性存成 JSON。

需求：查「华为品牌、并且带 5G 标签」的商品有多少。

**MySQL 的做法**：JSON 列本身不能直接建普通索引，要借助两个东西。

```sql
CREATE TABLE product_doc (
    id    BIGINT PRIMARY KEY,
    name  VARCHAR(64) NOT NULL,
    attrs JSON NOT NULL,
    -- 生成列：把 JSON 里的 brand 提出来变成一个普通列，才能建普通索引
    brand VARCHAR(32) AS (attrs->>'$.brand') STORED
);
CREATE INDEX idx_brand ON product_doc (brand);
-- 多值索引（8.0.17+）：数组里的每个元素都进索引，配合 MEMBER OF 使用
CREATE INDEX idx_tags ON product_doc ((CAST(attrs->'$.tags' AS CHAR(16) ARRAY)));

SELECT COUNT(*) FROM product_doc
WHERE brand = '华为' AND '5G' MEMBER OF (attrs->'$.tags');
```

**PostgreSQL 的做法**：JSONB 加一个 GIN 索引，**整个 JSON 的所有键值都进了索引**。

```sql
CREATE TABLE product_doc (id BIGINT PRIMARY KEY, name VARCHAR(64) NOT NULL, attrs JSONB NOT NULL);
CREATE INDEX idx_attrs ON product_doc USING GIN (attrs jsonb_path_ops);

-- @> 是「包含」：attrs 里包含 brand=华为，并且 tags 数组里包含 5G
SELECT COUNT(*) FROM product_doc WHERE attrs @> '{"brand": "华为", "tags": ["5G"]}';
```

实际结果（5 万行，命中 2142 行）：

```
[MySQL] 没有索引：平均 27.12 ms   Table scan on product_doc
[MySQL] 有索引：  平均 16.7 ms    Index lookup on product_doc using idx_brand (brand='华为')
                                   然后再逐行过滤 '5G' member of ...

[PostgreSQL] 没有索引：平均 28.5 ms   Seq Scan on product_doc
[PostgreSQL] 有索引：  平均 2.5 ms    Bitmap Index Scan on idx_attrs
```

几个观察：

- MySQL 的优化器只选了 `idx_brand` 一个索引，再逐行检查标签。如果只按标签查（`WHERE '5G' MEMBER OF (...)`），就会用上多值索引。**每个要查的 JSON 字段都要单独想办法建索引**。
- PostgreSQL 一个 GIN 索引同时覆盖了品牌和标签两个条件，**新加一个属性也不用改索引**。
- 这里命中的行比较多（4% 左右），索引的优势不算大。条件越精确、命中越少，索引的优势越明显。

结论：**偶尔存点 JSON、按一两个固定字段查**，MySQL 的 JSON + 生成列完全够用。**JSON 是核心数据、查询条件五花八门**，PostgreSQL 的 JSONB 明显更顺手。如果连「关系」都很少，几乎全是文档，那就该看看 [4.6 MongoDB](./06-mongodb.md) 了。

---

## 4.4.6 一个库扛不住了：读写分离、分库分表、ShardingSphere

### 先看演进路线

数据库的扩展是有顺序的，**越往后越贵、越难回头**。每一步都要等前一步真的做到头了再走下一步：

```mermaid
flowchart LR
    A[单库<br/>加索引、优化 SQL] --> B[加缓存<br/>Redis 挡住热点读]
    B --> C[读写分离<br/>一主多从]
    C --> D[垂直拆分<br/>按业务拆成多个库]
    D --> E[水平拆分<br/>分库分表]
    E --> F[或者：换分布式数据库<br/>TiDB 等]
```

### 读写分离：一个账房记账，几个账房抄账给人查

**做法**：一台**主库**负责所有写入，通过复制把数据同步到一台或几台**从库**，读请求分给从库。

**什么时候做**：

- 读写比很高（比如 10:1 以上），并且**主库 CPU 主要消耗在读上**；
- 已经加了缓存，读压力还是大；
- 有一些很重的查询（报表、导出、后台搜索）会拖慢主库，想把它们隔离到从库。

**什么时候别做**：写入才是瓶颈（从库帮不了写）；或者业务大量「写完马上读」。

**最大的坑：主从延迟**。主库写完，从库可能几毫秒到几秒后才有。用户下完单马上去「我的订单」查，请求打到从库，订单不见了。解决办法：

- **写完马上要读的场景，强制读主库**（ShardingSphere 和很多框架都支持在一个请求或事务里强制走主库）；
- 事务里的读一律走主库；
- 监控复制延迟，延迟过大时自动把读切回主库。

### 分库分表：账本太厚，拆成很多本

**垂直拆分**（按业务拆库）：用户库、订单库、商品库分开。这通常跟着微服务拆分自然发生（见 [2.6 微服务](../02-macro/06-microservices.md)），每个服务一个库，相对简单。

**水平拆分**（同一张表拆成多张）：订单表按 `user_id` 取模，拆成 2 个库、每个库 4 张表，一共 8 张 `t_order_x`。这才是通常说的「分库分表」，难度大得多。

**什么时候需要水平拆分**，满足下面任意一条，并且前面的手段都用过了：

- 单表数据量到了**几亿行**，并且冷热数据分不开（不能简单归档）；
- 单库数据量到了几 TB，备份、恢复、加索引都要以小时计；
- **写入**到了单机上限（每秒上万次写入，主库 CPU 或磁盘 IO 打满）。

**什么时候别做**：单表几千万行（加对索引毫无压力）；觉得「以后可能会大」（先把分片键想好就行，真到了再拆）；读多写少（读写分离加缓存就够）。

**分库分表带来的代价**，做之前一定要想清楚：

| 代价 | 说明 |
| --- | --- |
| 必须带**分片键**查询 | 按 `user_id` 分片，「查某个用户的订单」很快；「按订单号查」「按商家查」就要查所有分片，或者另建一张「订单号 → user_id」的映射表 |
| 跨分片的 JOIN、排序、分页 | 要么不支持，要么中间件把所有分片的结果拉回来合并，很慢。深分页更是灾难 |
| 全局唯一 ID | 不能再用自增主键，要用**雪花算法**（Snowflake）这类分布式 ID（见 [5.6](../05-distributed/06-distributed-id-lock.md)） |
| 跨分片事务 | 一个事务改了两个分片，就是分布式事务（见 [5.4 分布式事务](../05-distributed/04-distributed-transactions.md)），能避免就避免 |
| 扩容 | 从 8 张表扩到 16 张，数据要重新分布、迁移，非常痛苦。所以一开始就要**多分一些**（比如直接分 64 或 256 张表） |
| 后台和报表 | 运营要按各种条件查，只能把数据同步到 ES（[4.5](./05-elasticsearch.md)）或数仓去查 |

**分片键怎么选**：选「绝大多数查询都会带上」并且「分布均匀」的字段。电商订单通常选 `user_id`（买家看自己的订单最频繁），同一个用户的订单落在同一个分片，查询不用跨分片。

### ShardingSphere：让分库分表对代码透明

自己在代码里算「这条数据该去哪个库哪张表」，非常容易出错。**Apache ShardingSphere** 是最常用的开源分库分表中间件，有两种形态：

| | ShardingSphere-JDBC | ShardingSphere-Proxy |
| --- | --- | --- |
| 形态 | 一个 Java 库，替换你的数据源 | 一个独立的代理服务，伪装成 MySQL / PostgreSQL |
| 性能 | 好，没有额外网络跳 | 多一跳网络 |
| 支持的语言 | 只有 Java | **任何语言**，DBA 也能用命令行连上去 |
| 适合 | Java 应用 | 多语言、或者想让 DBA 统一管理 |

用 ShardingSphere-JDBC 时，业务代码照常写 `SELECT * FROM t_order WHERE user_id = ?`，配置文件告诉它怎么分。下面是一个**示意**配置（2 个库，每库 4 张表，外加读写分离），不同版本的配置格式有差异，用的时候以所用版本的官方文档为准：

```yaml
# 应用的数据源 URL 写成 jdbc:shardingsphere:classpath:sharding.yaml
dataSources:
  ds_0: { dataSourceClassName: com.zaxxer.hikari.HikariDataSource, jdbcUrl: "jdbc:mysql://db0:3306/shop", username: shop, password: shop }
  ds_1: { dataSourceClassName: com.zaxxer.hikari.HikariDataSource, jdbcUrl: "jdbc:mysql://db1:3306/shop", username: shop, password: shop }

rules:
  - !SHARDING
    tables:
      t_order:
        actualDataNodes: ds_${0..1}.t_order_${0..3}     # 一共 8 张真实的表
        databaseStrategy:
          standard: { shardingColumn: user_id, shardingAlgorithmName: db_mod }
        tableStrategy:
          standard: { shardingColumn: user_id, shardingAlgorithmName: table_mod }
        keyGenerateStrategy: { column: id, keyGeneratorName: snowflake }   # 雪花算法生成主键
    shardingAlgorithms:
      db_mod:
        type: INLINE
        props: { algorithm-expression: "ds_${user_id % 2}" }
      table_mod:
        type: INLINE
        # 注意：不能写 user_id % 4。偶数 user_id 都进 ds_0，再 % 4 只会落到 0 和 2 号表，另外两张永远是空的
        props: { algorithm-expression: "t_order_${user_id.intdiv(2) % 4}" }
    keyGenerators:
      snowflake: { type: SNOWFLAKE }
```

配置里那条注释是新手最常见的错误之一：**库和表用同一个字段取模时，两个模数要「错开」**，否则数据分布不均匀。

### 还有一条路：分布式数据库

TiDB、OceanBase、CockroachDB、各家云的 PolarDB-X 等分布式数据库，把分片、扩容、分布式事务都藏在数据库内部。应用看到的就是一个普通的 MySQL（或 PostgreSQL），加机器就能扩容。

- **好处**：不用改代码，不用选分片键，跨分片 JOIN 和事务都支持，扩容自动完成。
- **代价**：组件多，运维门槛高（或者付费用云服务）；单条 SQL 的延迟比单机 MySQL 高一些（多了网络和分布式事务的开销）；**数据量小的时候完全是浪费**，一般建议几百 GB 以上、并且确实在快速增长时再考虑。

我的建议：**数据量不到 1 TB、写入不到每秒几千次，单机 MySQL / PostgreSQL 加读写分离就够了。** 真到了单机装不下，新业务优先考虑分布式数据库，老业务已经深度依赖 MySQL 生态并且团队有经验的，用 ShardingSphere 分库分表也很成熟。

---

## 4.4.7 高可用与部署形态

| 形态 | 说明 | 适合 |
| --- | --- | --- |
| **单机** | 一台数据库，定期备份 | 开发、测试、内部小工具 |
| **主从复制 + 自动切换** | MySQL：异步或半同步复制，配合 Orchestrator、MHA 或 MySQL InnoDB Cluster（基于 MGR）切换。PostgreSQL：流复制，配合 **Patroni** 自动切换 | 自建生产环境的标准做法 |
| **云数据库（最推荐）** | 阿里云 RDS / PolarDB、腾讯云 TDSQL-C、AWS RDS / Aurora 等，高可用、备份、监控、扩容都托管 | **绝大多数公司的首选**，省下的 DBA 人力远比多花的钱值 |
| **分布式数据库** | TiDB、OceanBase 等，多副本，节点挂了自动切换 | 数据量和写入真的超过单机 |

几个生产必知的点：

- **备份要能恢复才算数**：每天全量 + 实时的 binlog / WAL 归档，并且**定期演练恢复**。主从复制不是备份，误删的数据会立刻同步到从库。
- **主从切换会丢数据吗**：MySQL 异步复制下，主库挂掉时还没传到从库的事务会丢。半同步复制（至少一个从库收到才算提交）、MGR、PostgreSQL 的同步复制可以做到不丢，代价是写入延迟变高。
- **连接池**：应用一定要用连接池（Java 用 HikariCP，Spring Boot 默认就是）。PostgreSQL 每个连接是一个**进程**，连接数上千就会吃掉大量内存，微服务多、实例多时要在前面加 **PgBouncer**。MySQL 是线程模型，好一些，但连接数也不是越多越好。
- **改表结构**：大表加列、加索引可能锁表。MySQL 8.0 的很多 DDL 支持 Online DDL（`ALGORITHM=INSTANT/INPLACE`），复杂的用 **gh-ost** 或 **pt-online-schema-change**；PostgreSQL 加索引用 `CREATE INDEX CONCURRENTLY`，加带默认值的列在 11 版以后很快。

`code/04-tools/rdbms/docker-compose.yml` 里用的是单机 `mysql:8.4` 和 `postgres:17`，只为了演示。

---

## 4.4.8 和相似工具对比：MySQL vs PostgreSQL vs TiDB

### 总对比

| | MySQL | PostgreSQL | TiDB |
| --- | --- | --- | --- |
| 最擅长 | 高并发的简单读写，互联网业务 | 复杂查询、JSON、GIS、扩展 | 海量数据、写入横向扩展 |
| 复杂查询 | 一般 | **最好** | 一般，有分析引擎 TiFlash 补强 |
| 半结构化数据 | JSON + 生成列 | **JSONB + GIN** | JSON |
| 扩容方式 | 读写分离 + 分库分表 | 读写分离 + 分库分表（或 Citus） | **加机器** |
| 并发写同一行 | 行锁 | 行锁 | 乐观 / 悲观事务都支持，冲突时可能要重试 |
| 运维门槛 | 低 | 低到中（要关注 VACUUM） | 中到高 |
| 生态 | 国内最成熟 | 全球增长最快 | 国内较多 |

### 按场景选

| 场景 | 推荐 | 为什么 |
| --- | --- | --- |
| 普通电商、SaaS 业务系统 | **MySQL 或 PostgreSQL，选团队熟的** | 两者都完全够用 |
| 国内互联网公司，后续可能分库分表 | MySQL | 中间件、经验、人才最多 |
| 商品属性多变、要按属性筛选 | PostgreSQL | JSONB + GIN |
| 外卖、地图、附近的门店 | PostgreSQL + PostGIS | 地理查询的事实标准 |
| AI 应用要存向量、做相似检索 | PostgreSQL + pgvector | 不用单独引入向量数据库（数据量特别大时再考虑专门的） |
| 复杂报表、数据分析 | PostgreSQL；量大用 ClickHouse 等分析型数据库 | 行存数据库不擅长扫大量数据做聚合 |
| 单库几 TB 以上、写入持续增长 | TiDB 等分布式数据库，或 MySQL + ShardingSphere | 单机装不下 |
| 金融核心系统、国产化要求 | OceanBase、TiDB、GaussDB 等 | 合规和高可用要求 |

### 一张决策树

```mermaid
flowchart TD
    A[要存业务数据] --> B{数据需要事务、<br/>强一致、多表关联？}
    B -- 是 --> C{预计数据量和写入<br/>会超过单机吗？}
    B -- 否，主要是文档或日志 --> M[看 4.5 ES / 4.6 MongoDB]
    C -- 不会，绝大多数情况 --> D{需要 GIS、向量、<br/>复杂 JSON、复杂报表？}
    D -- 是 --> PG[PostgreSQL]
    D -- 否 --> E[MySQL 或 PostgreSQL<br/>选团队熟的]
    C -- 会 --> F{团队有成熟的 MySQL<br/>分库分表经验？}
    F -- 有 --> G[MySQL + ShardingSphere]
    F -- 没有 --> H[TiDB 等分布式数据库<br/>或云厂商的分布式版本]
```

---

## 4.4.9 常见的坑

1. **索引失效的几种写法**。在索引列上用函数（`WHERE DATE(created_at) = '2026-12-01'`，改成范围 `created_at >= '2026-12-01' AND created_at < '2026-12-02'`）；隐式类型转换（`phone` 是字符串，却写 `WHERE phone = 13800000000`，MySQL 会把每行都转成数字比较）；`LIKE '%键盘'` 前面有通配符；联合索引不满足最左前缀。**写完 SQL 习惯性地 EXPLAIN 一下。**
2. **深分页**。`LIMIT 10 OFFSET 100000` 要先扫过前 10 万行再扔掉。改成「游标分页」：记住上一页最后一条的 `created_at` 和 `id`，下一页查 `WHERE (created_at, id) < (?, ?) ORDER BY created_at DESC, id DESC LIMIT 10`。
3. **先查再写，丢失更新**。就是例子第 3 步的朴素写法。扣减类操作一律用条件更新 `SET x = x - 1 WHERE x >= 1`，或者加锁。
4. **长事务和大事务**。在事务里调外部 HTTP 接口、发消息、等用户输入，事务一挂就是几秒甚至几分钟。行锁一直不释放，别人全在等；MySQL 的 undo 和 PostgreSQL 的旧版本都清理不掉。**事务里只做数据库操作，越短越好。**一次更新几百万行的大事务要分批。
5. **Spring 的 `@Transactional` 不生效**。同一个类里方法 A 调用带 `@Transactional` 的方法 B，B 的事务不生效（没走代理）；方法不是 `public`；异常被 catch 掉没抛出来；默认只对 `RuntimeException` 回滚。
6. **MySQL 的 `utf8` 不是真的 UTF-8**。它最多 3 个字节，存不了 emoji 和部分生僻字。**建库建表一律用 `utf8mb4`**（MySQL 8.0 默认就是）。
7. **PostgreSQL 的可重复读 / 串行化不写重试**。会遇到 40001 错误，直接报给用户就是 bug。用高隔离级别就要写重试。
8. **PostgreSQL 表膨胀**。频繁更新的表如果 autovacuum 跟不上（或者有长事务挡着），表和索引会越来越大，查询越来越慢。监控死元组数量和最老事务的时间。
9. **乐观锁用在高冲突场景**。例子里 200 人抢 100 件就重试了上千次。冲突多的场景用条件更新或悲观锁。
10. **大表直接加索引、改字段**。可能锁表几十分钟，线上服务全部超时。用 Online DDL、gh-ost，或 PostgreSQL 的 `CREATE INDEX CONCURRENTLY`，并且在低峰期做。
11. **过早分库分表**。几百万行的表就开始分，换来的是每个查询都要带分片键、无法 JOIN、运维复杂度翻倍。先把单库用到极致。
12. **读写分离后「写完读不到」**。写后立即读的地方强制走主库。
13. **时区**。数据库、应用、JDBC 连接串的时区不一致，时间差 8 小时。统一用 UTC 存储（PostgreSQL 用 `timestamptz`），展示时再转换。

---

## 4.4.10 总结：检查清单

**设计表时：**

- [ ] 每张表都有主键。MySQL 用自增或趋势递增的 ID（如雪花算法），避免随机 UUID 做聚簇索引导致页分裂。
- [ ] 字符集用 `utf8mb4`（MySQL），时间字段统一时区。
- [ ] 金额用 `DECIMAL` / `NUMERIC`，不要用 `FLOAT` / `DOUBLE`。
- [ ] 根据**真实查询**建联合索引，列顺序「先等值，再范围或排序」。不用的索引删掉。
- [ ] 想清楚以后可能的分片键，即使现在不分。

**写 SQL 和事务时：**

- [ ] 重要查询都 `EXPLAIN` 过，没有大表的全表扫描和不必要的排序。
- [ ] 扣减类操作用条件更新或锁，没有「先查再写新值」。
- [ ] 事务里没有外部调用，事务尽量短。
- [ ] 用 PostgreSQL 高隔离级别时，处理了 40001 重试。
- [ ] 多处加锁时顺序一致，防止死锁。

**上线和运维：**

- [ ] 用了连接池，连接数配置合理（PostgreSQL 多实例时考虑 PgBouncer）。
- [ ] 开启慢查询日志，定期看。
- [ ] 有自动备份，**演练过恢复**。
- [ ] 主从复制有监控（延迟、是否中断），有自动切换方案（或用云数据库）。
- [ ] 大表改结构用 Online DDL 工具，在低峰期做。

**扩展之前：**

- [ ] 索引、SQL、缓存、归档都做过了，监控证明单库确实到瓶颈。
- [ ] 读瓶颈先读写分离；写瓶颈或数据量太大再考虑分库分表或分布式数据库。
- [ ] 分库分表前想好分片键、全局 ID、跨分片查询方案和扩容方案。

---

## 动手练习

**练习 1（索引）**：订单表有联合索引 `(user_id, status, created_at)`。下面几条查询，哪些能用上这个索引？用上了几列？

- (a) `WHERE user_id = 42`
- (b) `WHERE status = 'PAID'`
- (c) `WHERE user_id = 42 AND created_at > '2026-12-01'`
- (d) `WHERE user_id = 42 AND status IN ('PAID', 'SHIPPED') ORDER BY created_at DESC`
- (e) `WHERE user_id = '42' AND status = 'PAID'`（`user_id` 是 `BIGINT`）

<details>
<summary>练习 1 参考答案</summary>

- (a) 能，用第一列 `user_id`。
- (b) 不能，不满足最左前缀。数据库可能全表扫描。（MySQL 8.0 在某些情况下有「跳跃扫描」Skip Scan，PostgreSQL 18 也加入了类似能力，但别依赖它。）
- (c) 能用 `user_id`，但 `created_at` 跳过了中间的 `status`，用不上来做范围定位，只能在 `user_id = 42` 的范围里逐个过滤（MySQL 的索引下推 ICP 会在索引层过滤，少回表）。
- (d) 能用 `user_id` 和 `status` 两列。但因为 `status` 是两个值，结果来自索引的两段，合起来**不再整体按 `created_at` 有序**，可能需要额外排序。
- (e) 能用。字符串常量 `'42'` 会被转成数字和 `BIGINT` 列比较，索引不受影响。反过来才危险：列是字符串、条件给数字，MySQL 会把每一行的列值转成数字，索引失效。
- 动手验证：在 `code/04-tools/rdbms` 里，用 `docker compose exec mysql mysql -ushop -pshop shop` 进去，自己 `EXPLAIN` 一下。

</details>

**练习 2（隔离级别）**：用 MySQL 默认的可重复读，下面的代码有什么问题？怎么改？

```java
@Transactional
public void addPoints(long userId, int delta) {
    int points = jdbc.queryForObject("SELECT points FROM member WHERE id = ?", Integer.class, userId);
    jdbc.update("UPDATE member SET points = ? WHERE id = ?", points + delta, userId);
}
```

<details>
<summary>练习 2 参考答案</summary>

这就是例子第 3 步的「朴素写法」：两个事务同时读到 100，都写回 110，丢了一次加分。可重复读救不了它，因为 `SELECT` 读的是快照。

改法（任选其一，第一种最好）：

1. 条件更新 / 原子更新：`UPDATE member SET points = points + ? WHERE id = ?`。
2. 悲观锁：`SELECT points FROM member WHERE id = ? FOR UPDATE`，再更新。
3. 乐观锁：加 `version` 列，`UPDATE ... WHERE id = ? AND version = ?`，影响 0 行就重试。

如果是 PostgreSQL 并且用了可重复读，第二个事务会报 40001 错误，不会丢数据，但要写重试。

</details>

**练习 3（扣库存）**：例子里条件更新是最快的。但如果需求变成「VIP 用户可以买到最后 10 件，普通用户在库存剩 10 件时就显示售罄」，还能用一条 SQL 吗？如果规则更复杂（要查用户等级、历史购买次数、限购数量），又该怎么做？

<details>
<summary>练习 3 参考答案</summary>

- 第一个需求还能用一条 SQL：普通用户 `WHERE id = 1 AND stock > 10`，VIP 用户 `WHERE id = 1 AND stock > 0`。条件在程序里决定，判断和扣减仍然在数据库里原子完成。
- 规则复杂时，常见做法是：**先在事务外做完所有「只读」的校验**（用户等级、限购规则），最后**扣库存这一步仍然用条件更新**。如果还要同时写「用户已购数量」，可以在同一个事务里用两条条件更新：`UPDATE product SET stock = stock - 1 WHERE id = ? AND stock > 0` 和 `UPDATE user_quota SET bought = bought + 1 WHERE user_id = ? AND bought < 限购数`，任何一条影响 0 行就回滚。
- 实在需要「读出来做复杂判断再写」，用悲观锁 `FOR UPDATE`，并且保持事务尽量短。

</details>

**练习 4（JSON）**：在 PostgreSQL 版的 `product_doc` 上，查「内存是 256 的手机」。`attrs @> '{"storage": 256}'` 能用上 GIN 索引吗？`(attrs->>'storage')::int >= 256` 呢？如果第二种查询很常见，怎么优化？

<details>
<summary>练习 4 参考答案</summary>

- `@>` 能用上 `jsonb_path_ops` 的 GIN 索引。
- `(attrs->>'storage')::int >= 256` 是范围查询，GIN 索引不支持，会全表扫描。
- 优化：建一个**表达式索引**（B-tree）：`CREATE INDEX idx_storage ON product_doc (((attrs->>'storage')::int));`，查询时写法要和索引表达式完全一致。MySQL 对应的做法是生成列 + 普通索引，就像例子里的 `brand`。
- 如果这个字段几乎每个商品都有、查询又很频繁，干脆把它提出来做成普通列，比塞在 JSON 里更好。

</details>

**练习 5（扩展时机）**：一个电商系统，订单表 4000 万行，主库 CPU 平时 70%，大促时 95%。慢查询日志里排名第一的是运营后台的「按商品名称模糊搜索订单」（`LIKE '%关键字%'`），排名第二的是「我的订单」分页查询（`OFFSET` 翻页）。团队提议马上分库分表。你怎么看？

<details>
<summary>练习 5 参考答案</summary>

先别分。4000 万行对单表来说不算大，CPU 高大概率是 SQL 的问题：

1. **运营后台的模糊搜索**不该在主库上跑。`LIKE '%关键字%'` 用不上 B-tree 索引，每次都全表扫描。短期：挪到从库（读写分离）；长期：把订单同步到 Elasticsearch 做搜索（见 [4.5](./05-elasticsearch.md)）。
2. **「我的订单」深分页**改成游标分页，并且确认有 `(user_id, status, created_at)` 这样的联合索引。
3. 看看有没有热点读可以加缓存。
4. 一年以前的订单归档到历史表。

做完这些，主库 CPU 很可能降到 30% 以下。分库分表要等到「写入」或「数据量」真的超出单机能力时再考虑，并且那时候也要先比较一下分布式数据库。

</details>

**练习 6（选型）**：下面三个新项目，各选什么数据库？

- (a) 一个社区团购小程序，商品、订单、团长，预计第一年 10 万用户。团队三个人都只用过 MySQL。
- (b) 一个外卖平台的「附近商家」服务，要按距离排序、按配送范围（多边形）判断能不能送。
- (c) 一个物联网平台，每天几十亿条设备上报数据，要能按设备和时间段查询，还要支持事务的设备管理功能。

<details>
<summary>练习 6 参考思路</summary>

- (a) **MySQL**，用云数据库（RDS）。团队熟悉最重要，10 万用户单库绰绰有余，不需要读写分离。
- (b) **PostgreSQL + PostGIS**。距离排序、点是否在多边形内，都是 PostGIS 的强项，并且有空间索引。用 MySQL 的空间功能也能做一部分，但 PostGIS 成熟得多。
- (c) 拆开看：**设备管理**（设备信息、权限、配置）需要事务，用 MySQL 或 PostgreSQL；**每天几十亿条上报数据**是时序数据，不适合放在普通业务库里，用 TimescaleDB（PostgreSQL 扩展）、专门的时序数据库，或者 Kafka + ClickHouse 这类组合。一个系统用多种存储很正常，**按数据的特点选存储**。

</details>

---

**上一节**：[4.3 RabbitMQ 与 RocketMQ：Kafka 之外的消息队列怎么选](./03-rabbitmq-rocketmq.md) ｜ **下一节**：[4.5 Elasticsearch：搜索与日志分析](./05-elasticsearch.md)
