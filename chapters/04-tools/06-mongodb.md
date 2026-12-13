# 4.6 MongoDB：什么时候值得用文档数据库

> 📺 配套视频：[videos/ch04-06-mongodb.mp4](../../videos/ch04-06-mongodb.mp4) ｜ 💻 代码：[code/04-tools/mongodb](../../code/04-tools/mongodb/)（Java 和 Python 各一份，`docker compose up --build` 一条命令启动）

前面两节，MySQL 和 PostgreSQL 管「账」，Elasticsearch 管「搜」。这一节说一个经常被问、也经常被用错的东西：**MongoDB**。

有人说「MongoDB 不用建表，开发快」，于是什么都往里放，最后发现要关联查询、要事务、要报表，处处别扭。也有人说「MongoDB 不靠谱，会丢数据」，那是十年前的老印象了。真实情况是：**MongoDB 在某些场景下确实比关系型数据库顺手，但这些场景比大多数人想的要少。** 而且 MySQL 和 PostgreSQL 都已经支持 JSON，很多时候根本不用引入一个新数据库。

学完这一节，你应该能回答：

1. **文档数据库**和关系型数据库，存数据的思路差在哪？
2. 商品详情这种「每个品类属性都不一样」的数据，用 MySQL 怎么建？用 MongoDB 怎么建？各自的麻烦在哪？
3. MongoDB 的**嵌入还是引用**怎么选？什么叫属性模式、计算模式、子集模式？
4. MongoDB 有事务吗？要什么条件？
5. **什么时候值得引入 MongoDB，什么时候 MySQL 的 JSON 列或 PostgreSQL 的 JSONB 就够了？**
6. MongoDB、MySQL JSON 列、PostgreSQL JSONB 怎么选？

---

## 4.6.1 一句话认识它：每道菜一个「档案袋」

还是饭馆。总账房（关系型数据库）用的是**统一格式的表格**：一张「菜品表」，列是固定的：编号、名称、价格、分类。所有菜都得按这个格子填。

问题来了。饭馆的东西越卖越杂：

- **炒菜**要记：辣度、主料、做法、几人份。
- **饮料**要记：冰 / 常温、杯型（中杯、大杯）、甜度。
- **套餐**要记：包含哪几道菜、可以换哪些。
- **外卖周边**（比如定制的杯子）要记：颜色、材质、尺寸。

统一表格怎么办？要么给表加几十列，大部分格子空着；要么再建一张「菜品属性表」，一行记一个属性（「12 号菜，辣度，中辣」），查的时候拼起来。都能做，但都别扭。

另一个办法是：**每道菜一个档案袋**。袋子里放一张这道菜自己的卡片，上面想写什么写什么。炒菜卡写辣度，饮料卡写杯型。客人的点评也可以挑最新的几条一起夹进去。要看某道菜的全部信息，**拿出一个袋子就够了**，不用去好几个本子里翻。

这就是**文档数据库**，MongoDB 是其中最流行的一个：

- 一个档案袋 = 一个**文档**（document），长得像 JSON；
- 一个放档案袋的柜子 = 一个**集合**（collection），相当于表，但不要求每个袋子格式一样；
- 一个柜子里可以按「辣度」「杯型」建索引卡，方便快速找袋子。

但档案袋也有它的麻烦：

- **每月对账**要把所有袋子里的价格加起来，比翻统一表格费劲（MongoDB 也能做，但 SQL 做报表更顺手）。
- 同一个信息**抄在了很多袋子里**（比如供应商电话），改的时候要改很多袋子。
- 袋子**不能无限塞**。评论有几万条，不可能全塞进一个袋子。

记住这个画面：**结构各不相同、经常整体拿出来看的东西，适合档案袋；格式统一、要互相关联、要对账的东西，适合统一表格。**

---

## 4.6.2 速度和能力对比

还是用「手机、T 恤、图书三种商品，每种属性和 SKU 都不一样」这个场景，比较四种做法：

| | MySQL 规范化多张表<br/>（商品、SKU、属性、评论） | MySQL 的 JSON 列 | PostgreSQL 的 JSONB | MongoDB |
| --- | --- | --- | --- | --- |
| 加一个新品类、新属性 | 新属性走 EAV 表不用改结构；要加列就得 `ALTER TABLE` | 不用改结构 | 不用改结构 | 不用改结构 |
| 读一个商品详情 | 4 到 5 次查询或 JOIN 拼起来 | 1 次（JSON 部分）+ SKU、评论另查 | 1 次（JSON 部分）+ SKU、评论另查 | **1 次**，属性、SKU、最新评论都在 |
| 按「任意属性」筛选 | EAV 表要多次 JOIN 或子查询，写起来很绕 | 生成列 + 索引，或多值索引；每个属性要单独准备 | **GIN 索引一个就够**，`@>` 包含查询 | 属性模式 + 一个复合索引 |
| 字段类型、必填约束 | **最强**：列类型、NOT NULL、外键 | 弱，要靠 `CHECK` 或应用层 | 弱，要靠 `CHECK` 或应用层 | 中等：`$jsonSchema` 校验 |
| 跨多条记录的事务 | 有，成熟 | 有 | 有 | 有（4.0 起），要副本集，用多了性能下降 |
| JOIN、复杂报表 | **最强** | 强（JSON 以外的部分） | 强 | 能做（`$lookup`、聚合管道），但写起来啰嗦 |
| 水平扩展（数据多到一台机器放不下） | 要分库分表（中间件），比较痛 | 同左 | 同左（或 Citus） | **原生分片**，加机器就行 |
| 团队要多学多运维的东西 | 无 | 无 | 无（如果本来就用 PG） | **一整套新数据库**：副本集、备份、监控、驱动 |

一句话：**MongoDB 的长处是「结构灵活 + 一次读完 + 原生分片」。前两条 MySQL JSON 列和 PostgreSQL JSONB 已经能做到七八成；第三条只有数据量真到那一步才用得上。**

例子里实测（3000 个商品，单节点）：

- 按「芯片 = 麒麟 9010、价格 ≤ 3000」筛选手机：用索引只扫描 **228** 个文档；不用索引要扫描全部 **3000** 个。
- 一次 `find` 就拿到商品的属性、全部 SKU、评分汇总、最新 3 条评论。

---

## 4.6.3 核心概念

### 文档和 BSON

MongoDB 里的一条数据叫**文档**，看起来就是 JSON：

```json
{
  "_id": 3,
  "name": "华为 手机 3",
  "category": "手机",
  "attrs": [
    {"k": "品牌", "v": "华为"},
    {"k": "芯片", "v": "麒麟 9010"},
    {"k": "屏幕", "v": "6.4英寸"},
    {"k": "电池", "v": "5200mAh"}
  ],
  "skus": [
    {"skuId": "P3-黑色-256GB", "color": "黑色", "storage": "256GB", "price": 2799, "stock": 18},
    {"skuId": "P3-黑色-512GB", "color": "黑色", "storage": "512GB", "price": 3799, "stock": 193}
  ],
  "rating": {"count": 9, "sum": 30, "avg": 3.33},
  "latestReviews": [
    {"user": "用户4370", "stars": 5, "text": "会回购", "createdAt": "2026-01-01T..."}
  ]
}
```

（例子里 3 号商品的真实文档，省略了两个 SKU 和两条评论。）

实际存储用的是 **BSON**（二进制 JSON），比 JSON 多了几种类型：日期、`ObjectId`、`Decimal128`（存钱用的精确小数）、二进制等。

几个要点：

- 每个文档都有 `_id`，相当于主键，自带唯一索引。不指定的话自动生成一个 `ObjectId`（12 字节，里面带时间戳，大致按时间递增）。
- 文档里可以套对象、套数组，数组里还能再套对象。
- **单个文档最大 16MB**。这是硬限制，后面会反复提到。

### 集合

**集合**相当于表，但**不强制结构**：同一个集合里，手机文档有「芯片」，T 恤文档有「材质」，完全没问题。这叫 **schema-less**（无模式）。

但「数据库不检查」不等于「没有结构」。结构只是从数据库挪到了代码里。一个文档少了 `price`，数据库不会报错，代码读的时候才炸。所以生产环境一般会给集合加**校验规则**（`$jsonSchema`），至少把关键字段管住。例子里就是这么做的。

### 嵌入还是引用

这是 MongoDB 建模**最核心**的问题。关系型数据库的套路是「拆表 + 外键 + JOIN」，MongoDB 多了一个选择：**把相关的数据直接嵌进同一个文档**。

| | 嵌入（embed） | 引用（reference） |
| --- | --- | --- |
| 写法 | SKU 数组放在商品文档里 | 评论单独一个集合，每条存 `productId` |
| 读 | 一次读完 | 要查两次，或用 `$lookup`（类似 JOIN） |
| 写 | 改商品和改 SKU 是同一个文档，**单文档操作天然原子** | 跨两个集合，要一致就得用事务 |
| 适合 | 数量有限、总是和主体一起读、不单独查的东西 | 数量无上限、经常单独查、单独分页的东西 |

经验法则：

- **一对少**（一个商品几个到几十个 SKU）：嵌入。
- **一对很多**（一个商品几百上万条评论）：引用。可以把最新几条**复制**一份嵌进来，方便详情页展示（后面的「子集模式」）。
- **多对多**（商品和标签、学生和课程）：一般存 ID 数组引用。
- **会单独修改、被很多地方共用的东西**（供应商信息）：引用。嵌入会导致改一处要改很多文档。

### 索引

和 MySQL 一样，MongoDB 的索引是 **B 树**，没有索引就是全集合扫描（`COLLSCAN`）。特别的地方：

- **多键索引**：给数组字段建索引，数组里的每个元素都会进索引。例子里的 `attrs.k`、`attrs.v`、`skus.price` 都是多键索引。
- **复合索引**也遵守**最左前缀**规则，和 MySQL 一样。
- `explain("executionStats")` 看执行计划：`IXSCAN` 是走了索引，`COLLSCAN` 是全扫描，`totalDocsExamined` 是扫描了多少个文档。

### 聚合管道

MongoDB 做统计用**聚合管道**：一组步骤，数据像流水线一样一步步过。

| 步骤 | 作用 | 相当于 SQL |
| --- | --- | --- |
| `$match` | 过滤 | `WHERE` |
| `$group` | 分组统计 | `GROUP BY` |
| `$sort`、`$limit` | 排序、取前几条 | `ORDER BY`、`LIMIT` |
| `$project` | 选字段、算新字段 | `SELECT a, b + c` |
| `$unwind` | 把数组拆成多行 | 没有直接对应，类似和子表 JOIN |
| `$lookup` | 关联另一个集合 | `LEFT JOIN` |

### 副本集、事务、分片

- **副本集**：一个主节点加若干从节点（一般一共 3 个），主节点挂了自动选出新的主。这是 MongoDB 生产环境的标准形态。
- **事务**：**单个文档的修改天然是原子的**，这是 MongoDB 鼓励「把一起变的东西放在一个文档里」的原因。跨文档、跨集合的事务从 4.0 开始支持，但**必须在副本集或分片集群上**，单机模式（standalone）用不了。例子里用了「只有一个成员的副本集」。
- **分片**：数据按**分片键**拆到多台机器上，应用连 `mongos` 路由，感觉不到数据被拆开了。这是 MongoDB 相对 MySQL 最大的「原生」优势之一。

---

## 4.6.4 同一个需求，MySQL 和 MongoDB 怎么建模

需求：电商的商品详情。

- 手机：品牌、芯片、屏幕、电池；SKU 是「颜色 × 存储」。
- T 恤：品牌、材质、版型；SKU 是「颜色 × 尺码」。
- 图书：作者、出版社、ISBN、页数；SKU 是「平装 / 精装」。
- 以后还会有新品类（咖啡豆：产地、烘焙度、处理法），不想每次都改表结构。
- 用户要能**按属性筛选**：「芯片是麒麟 9010、3000 元以内的手机」。
- 每个商品有评论，详情页显示评分和最新几条，评论区分页。

### 方案 A：MySQL 规范化多张表（EAV）

```sql
CREATE TABLE product (id BIGINT PRIMARY KEY, name VARCHAR(200), category VARCHAR(50));

-- 属性用「实体-属性-值」（EAV）表，一行一个属性，加新属性不用改表结构
CREATE TABLE product_attr (
  product_id BIGINT, attr_key VARCHAR(50), attr_value VARCHAR(200),
  PRIMARY KEY (product_id, attr_key),
  KEY idx_kv (attr_key, attr_value)
);

CREATE TABLE sku (
  sku_id VARCHAR(64) PRIMARY KEY, product_id BIGINT, price DECIMAL(10,2), stock INT,
  spec JSON,                -- 颜色、尺码、存储这些规格，每个品类不同，干脆用 JSON
  KEY idx_product (product_id)
);

CREATE TABLE review (
  id BIGINT PRIMARY KEY, product_id BIGINT, user_id BIGINT, stars TINYINT, content TEXT, created_at DATETIME,
  KEY idx_product_time (product_id, created_at)
);
```

按属性筛选：

```sql
SELECT p.id, p.name, MIN(s.price) AS min_price
FROM product p
JOIN product_attr a ON a.product_id = p.id AND a.attr_key = '芯片' AND a.attr_value = '麒麟 9010'
JOIN sku s ON s.product_id = p.id
WHERE p.category = '手机'
GROUP BY p.id, p.name
HAVING MIN(s.price) <= 3000;
```

这还只是一个属性条件。「芯片是麒麟 9010 **并且**屏幕 6.4 英寸」就要 JOIN 两次 `product_attr`，条件越多 JOIN 越多。而且 `attr_value` 全是字符串，「电池大于 5000mAh」这种数值比较很难做。

读一个商品详情要查 `product`、`product_attr`、`sku`、`review` 四张表。

**优点**：类型和约束清楚，报表、对账、和订单表关联都方便，团队都会。
**缺点**：EAV 查询绕，属性多了性能差；详情页要拼好几张表。

### 方案 B：MySQL 的 JSON 列 / PostgreSQL 的 JSONB

把属性放进一个 JSON 列，SKU 和评论还是单独的表：

```sql
-- PostgreSQL
CREATE TABLE product (id BIGINT PRIMARY KEY, name TEXT, category TEXT, attrs JSONB);
CREATE INDEX idx_attrs ON product USING GIN (attrs jsonb_path_ops);

SELECT id, name FROM product
WHERE category = '手机' AND attrs @> '{"芯片": "麒麟 9010"}';
```

**一个 GIN 索引支持任意属性的「等于」查询**，这是 PostgreSQL 的大杀器。[4.4 节](./04-mysql-postgresql.md)实测过：有索引从 28.5 ms 降到 2.5 ms。

MySQL 的 JSON 列要给每个常查的属性建一个**生成列 + 索引**，或者对数组用**多值索引**。能做，但每加一种「常查的属性」都要改一次表结构，灵活性打了折扣。

**优点**：不用引入新数据库；属性灵活，其他部分（SKU、订单、库存）照样享受关系型的全部能力。
**缺点**：JSON 内部没有类型约束；MySQL 的 JSON 索引不如 PG 灵活。

### 方案 C：MongoDB 文档

就是前面 4.6.3 那个文档。属性用 `attrs: [{k, v}]`，SKU 嵌在数组里，评分和最新评论也嵌在里面，评论全文在另一个集合。

```python
# 按任意属性筛选：一个复合索引 (category, attrs.k, attrs.v) 支持所有属性
db.products.find({
    "category": "手机",
    "attrs": {"$elemMatch": {"k": "芯片", "v": "麒麟 9010"}},
    "skus.price": {"$lte": 3000},
})
```

**优点**：一次读完整个详情；新品类、新属性直接插；按任意属性筛选只要一个索引；数据量大了可以原生分片。
**缺点**：多了一个数据库要运维；SKU 的库存在商品文档里，扣库存、和订单表关联、做财务报表都比 MySQL 麻烦。

### 实际项目里的常见做法

**混合**。电商系统里：

- **订单、库存、支付、账户**：MySQL / PostgreSQL。要事务、要对账、要关联，没有商量余地。
- **商品详情的展示部分**（属性、图文、规格参数）：MySQL JSON 列、PG JSONB 或 MongoDB 都行，看团队。
- **评论、浏览记录、日志型数据**：数据量大、结构简单、主要按「某个商品 / 某个用户」查，MongoDB 或者直接 MySQL 分表都行。
- **商品搜索**：Elasticsearch（[4.5 节](./05-elasticsearch.md)）。

也就是说，**引入 MongoDB 一般是「给一部分数据换个更顺手的家」，而不是把整个系统搬过去。**

---

## 4.6.5 什么时候该引入 MongoDB，什么时候别引入

### 该引入的信号

1. **数据结构天然各不相同，而且还在不停变**。比如商品详情、CMS 内容、表单系统（每个表单字段不同）、游戏里的玩家存档、物联网设备上报（每种设备字段不同）。
2. **数据总是「整块」读写**。一个商品详情页、一篇文章、一份配置，读的时候要全部，改的时候也是改这一块，很少跨多个对象关联。
3. **数据量大到单机放不下，而且访问模式简单**（基本都按某个 ID 查）。比如评论、消息、行为日志，几十亿条，按「用户 ID」或「商品 ID」查。MongoDB 原生分片比 MySQL 分库分表省心。
4. **团队已经有 MongoDB 的经验和运维能力**。这条很现实：会用的工具才是好工具。

### 不该引入（或者先别急着引入）的情况

1. **只是「有几个字段不确定」**。MySQL JSON 列或 PostgreSQL JSONB 就能解决，不用多养一个数据库。**这是最常见的情况。**
2. **核心交易数据**：订单、支付、库存、账户余额。要强约束、要多表事务、要对账，用关系型数据库。MongoDB 也能做，但你在跟它的设计方向较劲。
3. **大量关联查询和报表**。「每个城市每个品类上个月的销售额和退货率」，SQL 一条语句，MongoDB 要写一长串聚合管道，而且 `$lookup` 的性能远不如 JOIN。
4. **「不想设计表结构，想快点开发」**。这是最糟糕的理由。结构没有消失，只是从数据库挪进了代码，而且没有人检查了。半年后字段名有三种拼法，类型有两种（价格有的是数字有的是字符串）。
5. **数据量不大，单机 MySQL 完全撑得住**。几千万行以内，MySQL 加好索引都是毫秒级。没必要为了「将来可能要分片」引入 MongoDB。

### 一个快速判断

```mermaid
flowchart TD
    A[有一批数据存起来很别扭] --> B{是订单 / 支付 / 库存这类<br/>要强一致和对账的核心数据?}
    B -- 是 --> R1[用 MySQL / PostgreSQL<br/>不要犹豫]
    B -- 否 --> C{别扭的原因只是<br/>有些字段每条都不一样?}
    C -- 是 --> D{已经在用 PostgreSQL?}
    D -- 是 --> R2[JSONB + GIN 索引]
    D -- 否 --> R3[MySQL JSON 列<br/>+ 生成列 / 多值索引]
    C -- 否 --> E{数据量单机放不下<br/>且主要按某个 ID 查?}
    E -- 是 --> R4[MongoDB 分片<br/>或 MySQL 分库分表 / TiDB]
    E -- 否 --> F{结构多变 + 整块读写<br/>+ 团队会运维 MongoDB?}
    F -- 是 --> R5[MongoDB]
    F -- 否 --> R6[先用关系型数据库<br/>JSON 列兜底]
```

---

## 4.6.6 完整例子：商品详情和评论

> 完整代码在 [code/04-tools/mongodb](../../code/04-tools/mongodb/)，Java 版（Spring Boot + MongoDB 官方驱动）和 Python 版（FastAPI + PyMongo）做的事情完全一样，`python scripts/demo.py` 一键跑完所有步骤。

### 需求

1. 3000 个商品，手机、T 恤、图书各 1000 个，结构各不相同。约 3 万条评论。
2. 详情页：**一次查询**拿到属性、所有 SKU、评分、最新 3 条评论。
3. 按任意属性筛选：「芯片 = 麒麟 9010、有 SKU 不超过 3000 元的手机」。
4. 发评论：写评论的同时更新商品的评分和最新评论，**两件事要么都成功，要么都不发生**。
5. 统计：每个商品各星级多少条；每个品类多少商品、多少 SKU、价格区间、总库存。
6. 上新一个全新品类（咖啡豆），不改任何结构。缺关键字段的数据要被拦住。

### 设计：三个建模套路

| 套路 | 做法 | 解决什么 |
| --- | --- | --- |
| **属性模式**（Attribute Pattern） | 属性统一存成 `attrs: [{k: "芯片", v: "麒麟 9010"}, ...]`，而不是 `{"芯片": "麒麟 9010"}` | 字段名各不相同就没法统一建索引。变成 k/v 数组后，**一个** `(category, attrs.k, attrs.v)` 索引覆盖所有属性 |
| **计算模式**（Computed Pattern） | `rating: {count, sum, avg}` 提前算好存在商品里，每来一条评论就更新一次 | 详情页、列表页都要显示评分，不能每次都去数几千条评论 |
| **子集模式**（Subset Pattern） | 商品里只嵌最新 3 条评论；全部评论在 `reviews` 集合里 | 评论无上限，全嵌进去文档会越来越大，最终超过 16MB；只嵌一小部分，详情页又不用多查一次 |

评论用**引用**（单独集合，带 `productId`），SKU 用**嵌入**（数量少、总是和商品一起读）。

### 第 1 步：建集合、加校验规则、建索引

```python
# 校验规则：不强制完整结构，但关键字段必须有、类型必须对
PRODUCT_SCHEMA = {"$jsonSchema": {
    "bsonType": "object",
    "required": ["name", "category", "skus"],
    "properties": {
        "skus": {"bsonType": "array", "minItems": 1,
                 "items": {"bsonType": "object", "required": ["skuId", "price"],
                           "properties": {"price": {"bsonType": ["int", "long", "double", "decimal"], "minimum": 0}}}},
    },
}}
db.create_collection("products", validator=PRODUCT_SCHEMA)

# 属性模式：一个复合多键索引支持按任意属性筛选
db.products.create_index([("category", 1), ("attrs.k", 1), ("attrs.v", 1)], name="category_attrs")
db.products.create_index([("skus.price", 1)], name="sku_price")
# 评论按「商品 + 时间倒序」分页
db.reviews.create_index([("productId", 1), ("createdAt", -1)], name="product_time")
```

Java 版用的是官方驱动的 `Document`，写法几乎一模一样：

```java
db.createCollection("products", new CreateCollectionOptions()
        .validationOptions(new ValidationOptions().validator(PRODUCT_SCHEMA)));
products().createIndex(Indexes.ascending("category", "attrs.k", "attrs.v"),
        new IndexOptions().name("category_attrs"));
reviews().createIndex(Indexes.compoundIndex(Indexes.ascending("productId"), Indexes.descending("createdAt")),
        new IndexOptions().name("product_time"));
```

> 为什么 Java 版不用 Spring Data 的 `@Document` 实体类？因为这个例子的重点是「每个品类结构不同」，用固定的实体类反而表达不了。实际项目里，结构稳定的部分用实体类（`MongoTemplate` / `MongoRepository`），结构多变的部分用 `Map` 或 `Document`，两种可以混着用。

### 第 2 步：一次查询拿到详情

```
#3 [手机] 华为 手机 3
    属性：品牌=华为、芯片=麒麟 9010、屏幕=6.4英寸 …   SKU 4 个
    评分：{'count': 9, 'sum': 30, 'avg': 3.33}，嵌入最新评论 3 条
#1 [T恤] 安踏 T恤 1
    属性：品牌=安踏、材质=莫代尔、版型=常规 …   SKU 6 个，例如 {'skuId': 'T1-白色-M', 'color': '白色', 'size': 'M', 'price': 119, 'stock': 38}
```

一个 `find_one({"_id": 3})` 就够了。对比方案 A 要查四张表。

### 第 3 步：按任意属性筛选，看有没有用上索引

```python
flt = {"category": "手机",
       # $elemMatch：同一个数组元素要同时满足 k 和 v
       "attrs": {"$elemMatch": {"k": "芯片", "v": "麒麟 9010"}},
       "skus.price": {"$lte": 3000}}       # 只要有一个 SKU 不超过 3000 元
db.products.find(flt)
db.command("explain", {"find": "products", "filter": flt}, verbosity="executionStats")
```

实际结果：

```
命中 34 个，前两个：[{'id': 3, 'name': '华为 手机 3', 'minPrice': 2799}, {'id': 87, 'name': '华为 手机 87', 'minPrice': 2099}]
用索引：  计划 ['FETCH', 'IXSCAN category_attrs']，扫描文档 228 个
不用索引：计划 ['COLLSCAN']，扫描文档 3000 个
```

索引先用 `category + attrs.k + attrs.v` 找到 228 个「麒麟 9010 的手机」，再逐个检查价格，留下 34 个。数据量越大，差距越明显。

**`$elemMatch` 不能省**。如果写成 `{"attrs.k": "芯片", "attrs.v": "麒麟 9010"}`，意思是「attrs 里**有某个元素** k 是芯片，**有某个元素** v 是麒麟 9010」，两个条件可以落在不同的元素上。比如一个文档有 `{k: "芯片", v: "骁龙"}` 和 `{k: "备注", v: "麒麟 9010"}`，也会被匹配上。这是数组查询最常见的坑。

### 第 4 步：发评论，用事务保证一致

发评论要改两个地方：`reviews` 集合插一条，`products` 里的评分和最新评论更新。这是跨集合的写，要用**多文档事务**：

```python
def rating_pipeline(review: dict) -> list[dict]:
    """管道更新：数量 +1、总分 + stars、新评论放最前面只留 3 条，再重新算平均分"""
    return [
        {"$set": {"rating.count": {"$add": ["$rating.count", 1]},
                  "rating.sum": {"$add": ["$rating.sum", review["stars"]]},
                  "latestReviews": {"$slice": [{"$concatArrays": [[review_summary(review)], "$latestReviews"]}, 3]}}},
        {"$set": {"rating.avg": {"$round": [{"$divide": ["$rating.sum", "$rating.count"]}, 2]}}},
    ]

def work(session):
    db.reviews.insert_one(review, session=session)
    db.products.update_one({"_id": pid}, rating_pipeline(review), session=session)
    if fail:
        raise RuntimeError("模拟：写完评论、更新完汇总后，程序出错了")

with client.start_session() as session:
    session.with_transaction(work)      # 出错自动回滚；遇到临时错误会自动重试
```

Java 版，结构一模一样（`ratingPipeline` 和 Python 的 `rating_pipeline` 内容相同，这里省略）：

```java
try (ClientSession session = client.startSession()) {
    session.withTransaction(() -> {
        reviews().insertOne(session, review);
        // 管道更新：数量 +1、总分 + stars、重算平均分、最新评论只留 3 条
        UpdateResult res = products().updateOne(session, eq("_id", pid), ratingPipeline(review));
        if (res.getMatchedCount() == 0) {
            throw new ResponseStatusException(HttpStatus.NOT_FOUND, "商品不存在");
        }
        if (fail) {
            throw new IllegalStateException("模拟：写完评论、更新完汇总后，程序出错了");
        }
        return null;
    });
}
```

实际结果：

```
之前：评分 {'count': 9, 'sum': 30, 'avg': 3.33}
成功提交：committed=True，评分 {'count': 10, 'sum': 35, 'avg': 3.5}，评论表里 10 条
最新评论第一条：小王：续航很顶
中途出错：committed=False（模拟：写完评论、更新完汇总后，程序出错了）
回滚之后：评分 {'count': 10, 'sum': 35, 'avg': 3.5}，评论表里 10 条，两边都没变
```

几个细节：

- **「管道更新」**（`update_one` 的第二个参数是数组）可以在更新时引用文档自己的字段（`$rating.count`），一条语句里完成「加一、重算平均、截取前 3 条」，不用先读再写，**不会有并发覆盖的问题**。
- 平均分在数据库里用 `$round` 算，这样 Java 和 Python 的结果完全一致。
- 如果你只更新**一个文档**，根本不需要事务，单文档操作天然原子。能把「一起变的东西」放进同一个文档，就别用事务。
- 事务**必须在副本集上**。例子的 MongoDB 是一个「只有一个成员的副本集」，`docker-compose.yml` 的健康检查里会自动执行 `rs.initiate()`。

> 真实项目里，评分汇总不一定非要强一致。评论量大的话，可以先写评论，再用消息队列异步更新汇总（[4.2 节](./02-kafka.md)），几秒钟的延迟用户感觉不到，还省掉了事务的开销。例子里用事务是为了演示 MongoDB 能做到。

### 第 5 步：聚合统计

每个品类多少商品、多少 SKU、价格区间、总库存：

```python
db.products.aggregate([
    {"$unwind": "$skus"},                                  # 每个 SKU 拆成一行
    {"$group": {"_id": "$category", "products": {"$addToSet": "$_id"}, "skus": {"$sum": 1},
                "minPrice": {"$min": "$skus.price"}, "maxPrice": {"$max": "$skus.price"},
                "stock": {"$sum": "$skus.stock"}}},
    {"$project": {"_id": 0, "category": "$_id", "products": {"$size": "$products"},
                  "skus": 1, "minPrice": 1, "maxPrice": 1, "stock": 1}},
    {"$sort": {"category": 1}},
])
```

```
T恤：商品 1000 个，SKU 6000 个，价格 59~249，总库存 292465
图书：商品 1000 个，SKU 2000 个，价格 39~148，总库存 306132
手机：商品 1000 个，SKU 4000 个，价格 1999~8899，总库存 398002
```

能做，但对比一下 SQL：`SELECT category, COUNT(DISTINCT product_id), COUNT(*), MIN(price), MAX(price), SUM(stock) FROM sku JOIN product ... GROUP BY category`。报表越复杂，SQL 的优势越大。

### 第 6 步：新品类直接上

```
新增咖啡豆：200 {'inserted': 90001, 'category': '咖啡'}
马上就能按新属性筛选：烘焙度=浅烘 且 100 元以内，命中 1 个，用的计划 ['FETCH', 'IXSCAN category_attrs']
缺少 skus 的文档：400 文档校验失败（缺少必填字段或类型不对）：Document failed validation
同一个 _id 再插一次：409 商品 ID 已存在
```

咖啡豆带着「产地、烘焙度、处理法」三个全新属性插进来，**没有改任何结构，没有加任何索引**，马上就能按「烘焙度 = 浅烘」筛选，而且用的还是原来那个 `category_attrs` 索引。这就是属性模式的价值。

同时，校验规则拦住了「忘了填 SKU」的数据。灵活和约束不矛盾。

---

## 4.6.7 文档建模的几条规矩

关系型数据库建模的问题是「数据之间是什么关系」，然后按范式拆表。MongoDB 建模的问题是「**应用怎么读写这些数据**」，然后按读写方式组织文档。

1. **一起读的放一起**。详情页要的属性、SKU，放进同一个文档。
2. **无上限的不要嵌**。评论、订单记录、日志，数量会一直增长，嵌进去迟早超过 16MB，而且文档越大每次读写越慢。用引用，需要的话复制一小部分进来（子集模式）。
3. **一起改的放一起**。单文档修改是原子的，放在一起就不需要事务。
4. **会被很多地方共用、又会单独改的，用引用**。供应商信息嵌进 1 万个商品里，改一次电话号码要改 1 万个文档。
5. **允许适当冗余，但要想好怎么同步**。商品名复制到订单里是对的（订单要记下单时的名字）；复制到评论里，商品改名后评论里的就过时了，要么接受，要么异步更新。
6. **字段名要统一**。数据库不管，团队要管。定好命名规范（驼峰还是下划线），关键字段加 `$jsonSchema` 校验。
7. **先想清楚查询，再定索引和分片键**。MongoDB 的「灵活」是写入时的灵活，查询时照样需要合适的索引，否则就是全集合扫描。

几个常用的建模套路，名字记一下，查资料用得上：

| 套路 | 一句话 |
| --- | --- |
| 属性模式（Attribute） | 各不相同的字段变成 `[{k, v}]`，一个索引管所有 |
| 计算模式（Computed） | 经常要算的汇总值提前算好存起来 |
| 子集模式（Subset） | 大量子数据只嵌最常用的一小部分 |
| 扩展引用（Extended Reference） | 引用的同时复制几个常用字段（比如订单里存商品 ID + 名称 + 价格） |
| 分桶模式（Bucket） | 时序数据按时间段装桶，一小时的传感器数据放一个文档 |
| 版本模式（Schema Versioning） | 文档里存 `schemaVersion`，新旧结构共存，代码按版本处理 |

---

## 4.6.8 高可用与部署形态

| 形态 | 说明 | 适合 |
| --- | --- | --- |
| **单机（standalone）** | 一个 `mongod`，不能用事务 | 只适合玩一玩 |
| **单成员副本集** | 例子里的形态，能用事务，但没有高可用 | 开发、测试 |
| **三成员副本集** | 1 主 2 从，主挂了十几秒内自动切换 | **生产环境的起点**，大多数项目到这一步就够了 |
| **分片集群** | 多个分片（每个分片是一个副本集）+ 配置服务器副本集 + `mongos` 路由 | 数据量或写入量单个副本集撑不住 |
| **云托管** | MongoDB Atlas、阿里云 / 腾讯云的 MongoDB 服务 | **大多数团队的首选**，省掉备份、升级、监控 |

几个生产必知的点：

- **写关注（write concern）**：`w: "majority"` 表示多数节点写成功才返回，主节点挂了数据也不丢。MongoDB 5.0 开始默认就是 `majority`。早年「MongoDB 会丢数据」的名声，很大程度来自当年默认只写主节点、甚至不等确认。
- **读偏好（read preference）**：默认读主节点。改成读从节点可以分担压力，但会读到稍旧的数据，和 MySQL 读写分离的主从延迟问题一样。
- **分片键一旦选定很难改**（新版本支持重新分片，但代价很大）。选分片键的原则：**基数高**（值足够多）、**分布均匀**、**查询经常带上它**。评论按 `productId` 分片，查某个商品的评论只去一个分片。用自增 ID 或时间戳做分片键，所有写入都会挤到最后一个分片，这是经典错误。
- **内存**：WiredTiger 存储引擎默认用（内存 - 1GB）的一半做缓存。**常用数据和索引要能放进内存**，否则性能断崖式下降。
- **备份**：`mongodump` 适合小数据；大数据用文件系统快照或云服务的连续备份。
- **安全**：默认不开认证。生产环境**一定要开认证**、不暴露公网。被扫到后数据被删、留一个勒索文档，这种事出过很多次。

---

## 4.6.9 和相似工具对比：MongoDB vs MySQL JSON 列 vs PostgreSQL JSONB

### 总对比

| | MySQL JSON 列 | PostgreSQL JSONB | MongoDB |
| --- | --- | --- | --- |
| 存储 | 二进制 JSON，可以按路径部分更新 | 二进制 JSON，更新时整体重写 | BSON，按字段更新 |
| 索引 | 生成列 + 普通索引；多值索引（数组） | **GIN 索引一个覆盖所有键**；也可以对表达式建 B 树索引 | 任意字段、嵌套字段、数组都能建索引；复合、多键、文本、地理、TTL |
| 查询语法 | `->`、`->>`、`JSON_EXTRACT`、`MEMBER OF` | `->`、`->>`、`@>`、`?`、JSONPath | MongoDB 查询语言、聚合管道 |
| 结构约束 | `CHECK` + `JSON_SCHEMA_VALID` | `CHECK` 约束 | `$jsonSchema` 校验 |
| 和表的其他列一起用 | **可以**，JSON 只是一列，其他列照常 JOIN、事务 | **可以** | 没有「其他列」，全是文档 |
| 事务 | 完整 | 完整 | 有，需要副本集，跨分片事务开销更大 |
| 水平扩展 | 分库分表中间件 | Citus 等扩展 | **原生分片** |
| 引入成本 | 零（已经在用 MySQL） | 零（已经在用 PG） | 一个新数据库 |

### 怎么选

- **已经在用 PostgreSQL**：JSONB 几乎能覆盖 MongoDB 在「灵活结构」上的所有优点，还保留了 SQL、JOIN、事务和约束。**绝大多数情况不需要 MongoDB。**
- **已经在用 MySQL，JSON 只是一小部分**：JSON 列 + 生成列索引。常查的属性就那么几个，每个建一个生成列就行。
- **结构多变的数据是系统的主体**（内容平台、表单系统、物联网设备数据、游戏存档），**而且数据量大、要水平扩展**：MongoDB 更顺手。
- **核心交易系统**：关系型数据库。

### 其他文档类 / NoSQL 选择

| 工具 | 一句话 |
| --- | --- |
| **Amazon DynamoDB** | AWS 全托管的键值 / 文档数据库，按访问量付费，查询方式受限（必须围绕主键设计），适合 AWS 上的高并发简单访问 |
| **Couchbase** | 文档数据库 + 内置缓存，支持类 SQL 查询（N1QL） |
| **Elasticsearch** | 也存 JSON 文档，但它是**搜索引擎**，不是主存储（[4.5 节](./05-elasticsearch.md)） |
| **Redis（RedisJSON）** | 内存里的 JSON，快但贵，适合缓存不适合主存储（[4.1 节](./01-redis.md)） |
| **FerretDB** | 用 PostgreSQL 做底层、兼容 MongoDB 协议的开源项目，想用 MongoDB 的接口又想留在 PG 生态时可以看看 |

### 一张决策树

```mermaid
flowchart TD
    A[要存结构不固定的数据] --> B{现在用的数据库是?}
    B -- PostgreSQL --> C[JSONB + GIN 索引<br/>先用它，基本够了]
    B -- MySQL --> D{要按很多不同的属性筛选?}
    D -- 否，常查的就几个 --> E[JSON 列 + 生成列索引]
    D -- 是 --> F{这部分数据量大、<br/>是系统的主体?}
    F -- 否 --> G[JSON 列 + 多值索引<br/>或考虑迁到 PostgreSQL]
    F -- 是 --> H{团队能运维 MongoDB<br/>或者用云托管?}
    H -- 是 --> I[MongoDB<br/>只放这部分数据]
    H -- 否 --> G
    B -- 新项目还没定 --> J{核心是交易 / 订单 / 账务?}
    J -- 是 --> K[PostgreSQL 或 MySQL]
    J -- 否，主体是内容 / 文档 / 设备数据 --> I
```

---

## 4.6.10 常见的坑

1. **把「无模式」当成「不用设计」**。字段名有 `userId`、`user_id`、`uid` 三种，价格有数字也有字符串。查询漏数据、代码到处是 `if`。一开始就定好结构，关键字段加 `$jsonSchema`，代码里用统一的模型类。
2. **无上限数组**。把所有评论、所有操作记录嵌进一个文档。文档越来越大，读写越来越慢，最后撞上 16MB 直接写不进去。数量没有上限的，用单独的集合。
3. **数组查询不用 `$elemMatch`**。多个条件落在不同的数组元素上，查出不该有的结果。对数组里的对象做多条件查询，一律用 `$elemMatch`。
4. **没建索引**。MongoDB 不会因为「灵活」就变快，没有索引就是全集合扫描。上线前每个查询都 `explain` 一下，看到 `COLLSCAN` 就要警惕。
5. **在单机模式下用事务**。报错 `Transaction numbers are only allowed on a replica set member or mongos`。开发环境也起一个单成员副本集。
6. **滥用事务**。把 MongoDB 当 MySQL 用，到处都是多文档事务。事务有性能开销，默认 60 秒超时，跨分片更贵。先想想能不能把一起变的数据放进同一个文档。
7. **用 MongoDB 做核心交易**。订单、库存、余额用文档存，然后发现要对账、要多表关联、要严格约束，处处要自己写代码补。核心交易用关系型数据库。
8. **`$lookup` 当 JOIN 用**。偶尔用没问题，如果几乎每个查询都要 `$lookup`，说明数据本来就是关系型的，选错了数据库，或者建模没按读写方式来。
9. **分片键选错**。用自增 ID 或时间戳，写入全挤在一个分片；用基数很低的字段（比如「性别」），数据分不开。选高基数、分布均匀、查询常带的字段，或者用哈希分片。
10. **深分页用 `skip`**。`skip(100000)` 要先跳过十万条，越翻越慢。用「上一页最后一条的 `createdAt` + `_id`」做条件往后查（和 MySQL 的游标分页一样）。
11. **钱用浮点数存**。`0.1 + 0.2` 不等于 `0.3`。金额用 `Decimal128`，或者存成「分」的整数。（例子里价格都是整数元，所以直接用了整数。）
12. **不开认证、暴露公网**。MongoDB 历史上被大规模勒索过。生产环境开认证、只在内网、开 TLS。

---

## 4.6.11 总结：检查清单

**引入之前：**

- [ ] 说得出为什么 MySQL JSON 列 / PostgreSQL JSONB 不够用。
- [ ] 确认要放进 MongoDB 的不是订单、支付、库存这类核心交易数据。
- [ ] 想好了谁来运维（自建副本集还是云托管），备份怎么做。

**建模时：**

- [ ] 先列出主要的读写方式，再决定嵌入还是引用。
- [ ] 数量没有上限的子数据用单独的集合，不嵌进主文档。
- [ ] 一起修改的字段尽量在同一个文档里，减少对事务的依赖。
- [ ] 结构多变的属性用属性模式 `[{k, v}]`，配一个复合索引。
- [ ] 定好字段命名规范，关键字段加 `$jsonSchema` 校验。
- [ ] 金额用 `Decimal128` 或整数（分）。

**写查询时：**

- [ ] 每个常用查询都有索引，用 `explain` 确认是 `IXSCAN` 不是 `COLLSCAN`。
- [ ] 数组里的对象多条件查询用 `$elemMatch`。
- [ ] 分页不用大 `skip`，用游标分页。
- [ ] 跨文档要一致才用事务，并且在副本集上。
- [ ] 更新时尽量用 `$inc`、`$push`、管道更新这类原子操作，不要「读出来改完再整个写回去」。

**上线和运维：**

- [ ] 生产环境至少三成员副本集，写关注 `majority`。
- [ ] 开启认证和 TLS，不暴露公网。
- [ ] 常用数据和索引能放进内存，监控缓存命中、慢查询、复制延迟。
- [ ] 如果要分片：分片键高基数、分布均匀、查询常带，上线前用真实数据验证过。
- [ ] 有定期备份，演练过恢复。

---

## 动手练习

**练习 1（嵌入还是引用）**：下面这些数据，在 MongoDB 里应该嵌入到主文档，还是单独一个集合？

1. 用户的收货地址（一般 1 到 5 个）
2. 用户的订单
3. 文章的标签
4. 文章的评论
5. 商品的供应商信息（一个供应商供几百种商品，信息偶尔会改）

<details>
<summary>练习 1 参考答案</summary>

1. **收货地址：嵌入用户文档**。数量少、有上限，总是和用户一起读，不会被别人共用。
2. **订单：单独集合**（而且更适合放在关系型数据库）。数量无上限，要单独查询、分页、统计，还要和支付、库存一致。
3. **标签：嵌入**，存成字符串数组 `tags: ["Java", "微服务"]`，再建一个多键索引，按标签找文章很方便。
4. **评论：单独集合**。数量无上限。如果详情页要显示最新几条，用子集模式复制一小部分进文章文档。
5. **供应商：单独集合，商品里存供应商 ID**（引用）。被很多商品共用，又会单独修改，嵌入的话改一次要改几百个文档。如果商品列表经常要显示供应商名称，可以用扩展引用：存 `{supplierId, supplierName}`，改名时异步批量更新。

</details>

**练习 2（数组查询）**：商品文档的属性是 `attrs: [{k, v}]`。小张写了这样一个查询，想找「品牌是小米」的手机：

```python
db.products.find({"category": "手机", "attrs.k": "品牌", "attrs.v": "小米"})
```

这个查询有什么问题？什么样的文档会被错误地查出来？怎么改？

<details>
<summary>练习 2 参考答案</summary>

- 问题：`"attrs.k": "品牌"` 和 `"attrs.v": "小米"` 是两个独立的条件，只要求数组里**有某个元素**的 k 是「品牌」，**有某个元素**的 v 是「小米」，不要求是同一个元素。
- 会被错查出来的文档：比如 `attrs: [{k: "品牌", v: "华为"}, {k: "芯片", v: "小米"}]`（假设有个芯片叫这个名字），或者某个属性的值碰巧是「小米」。
- 改法：

```python
db.products.find({"category": "手机", "attrs": {"$elemMatch": {"k": "品牌", "v": "小米"}}})
```

- 两个查询都能用上 `(category, attrs.k, attrs.v)` 索引，但只有 `$elemMatch` 的结果是对的。可以在例子里把 `/search` 的 `$elemMatch` 去掉试一试。

</details>

**练习 3（16MB 限制）**：一个热门商品有 50 万条评论，每条评论平均 300 字节。如果全部嵌进商品文档，会发生什么？就算没超过 16MB，文档很大会带来什么问题？

<details>
<summary>练习 3 参考答案</summary>

- 50 万 × 300 字节 ≈ 150MB，远超 16MB，**写不进去**，插入第 5 万多条评论左右就会报错。
- 就算没超（比如 5 万条，约 15MB），问题也很大：
  - 每次读商品详情都要读 15MB，网络和内存吃不消。即使用投影只取部分字段，服务端也要处理整个文档。
  - 每次加一条评论都要修改这个大文档，并发写的时候大家都在抢同一个文档。
  - 缓存里放不下几个这样的文档，常用数据挤不进内存。
- 正确做法：评论单独一个集合，按 `(productId, createdAt)` 建索引分页；商品里只放评分汇总（计算模式）和最新几条（子集模式），就是例子里的做法。

</details>

**练习 4（选型）**：下面几个场景，你会用 MongoDB、MySQL JSON 列、PostgreSQL JSONB 中的哪个？说说理由。

1. 一个已经用 PostgreSQL 的 SaaS 系统，要让每个客户给「工单」加自定义字段，并且能按自定义字段筛选。
2. 一个物联网平台，接入几百种设备，每种设备上报的字段完全不同，每天 10 亿条数据，主要按设备 ID 和时间查。
3. 一个已经用 MySQL 的电商系统，商品要加「规格参数」，常查的就是品牌和颜色两个。
4. 一个新的银行核心账务系统。

<details>
<summary>练习 4 参考答案</summary>

1. **PostgreSQL JSONB**。已经在用 PG，自定义字段存进 `custom_fields JSONB`，一个 GIN 索引就能支持按任意自定义字段筛选，工单其他字段照样用 SQL 和事务。没必要引入 MongoDB。
2. **MongoDB**（或者专门的时序数据库）。结构各不相同、数据量巨大要水平扩展、访问模式简单（按设备 ID + 时间），正好是 MongoDB 的长处。可以用分桶模式（每个设备每小时一个文档），按设备 ID 哈希分片。另外也值得看看时序数据库（MongoDB 自带时序集合，或者 TDengine、InfluxDB 等）。
3. **MySQL JSON 列**。已经在用 MySQL，常查的只有品牌和颜色，给这两个属性各建一个生成列加索引就行，其他规格参数只用来展示，存在 JSON 里不建索引。
4. **关系型数据库**（PostgreSQL、MySQL，或者需要分布式就用 TiDB、OceanBase 这类）。账务要强一致、要严格约束、要复杂对账和审计，这是关系型数据库最擅长的，文档数据库在这里没有优势。

</details>

**练习 5（并发更新）**：小王发评论时这样更新商品评分：

```python
p = db.products.find_one({"_id": pid})
count = p["rating"]["count"] + 1
total = p["rating"]["sum"] + stars
db.products.update_one({"_id": pid}, {"$set": {"rating": {"count": count, "sum": total, "avg": round(total / count, 2)}}})
```

两个用户同时给同一个商品发评论，会发生什么？怎么改？

<details>
<summary>练习 5 参考答案</summary>

- 会发生**丢失更新**：两个请求都读到 `count = 9`，都算出 10，都写回 10。实际有 11 条评论，评分里只记了 10 条。这和 [4.4 节](./04-mysql-postgresql.md)的超卖是同一个问题：「先读再写」。
- 改法一：用原子操作 `$inc`，让数据库自己加：

```python
db.products.update_one({"_id": pid}, {"$inc": {"rating.count": 1, "rating.sum": stars}})
```

  平均分可以读的时候再算（`sum / count`），或者再接一步更新。

- 改法二：用**管道更新**，在一条语句里完成加一和重算平均，就是例子里的做法：

```python
db.products.update_one({"_id": pid}, [
    {"$set": {"rating.count": {"$add": ["$rating.count", 1]},
              "rating.sum": {"$add": ["$rating.sum", stars]}}},
    {"$set": {"rating.avg": {"$round": [{"$divide": ["$rating.sum", "$rating.count"]}, 2]}}},
])
```

- 单个文档的一次更新是原子的，所以两种写法都不会丢更新，也都不需要事务。

</details>

---

**上一节**：[4.5 Elasticsearch：搜索与日志分析](./05-elasticsearch.md) ｜ **下一节**：[4.7 Nginx 与 API 网关（Spring Cloud Gateway / Kong）](./07-nginx-gateway.md)
