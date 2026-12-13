# MongoDB 实战范例（Java + Python）

对应正文：[第 4 章 4.6 MongoDB](../../../chapters/04-tools/06-mongodb.md)

场景是电商的**商品详情和评论**：手机、T 恤、图书的属性和 SKU 结构完全不同，评论又多又一直在涨。同一套接口，分别用 **Java（Spring Boot 3 + MongoDB 官方 Java 驱动）** 和 **Python（FastAPI + PyMongo）** 实现。两边用同一个算法造数据，结果一模一样，可以对照着看。

| 演示点 | 接口 | 看什么 | Java 代码 | Python 代码 |
| --- | --- | --- | --- | --- |
| 建集合造数据 | `POST /setup` | 校验规则（`$jsonSchema`）、3 个索引、3000 个商品、约 3 万条评论 | `MongoDemoService.setup` | `main.py` 的 `setup` |
| 商品详情 | `GET /products/{id}` | 一次查询拿到属性、SKU、评分汇总、最新 3 条评论 | `getProduct` | `get_product` |
| 按任意属性筛选 | `GET /search?category=&attr=k:v&max_price=` | 「属性模式」`attrs:[{k,v}]` + 一个复合索引；用索引和全表扫描各扫了多少文档 | `search` | `search` |
| 发表评论 | `POST /products/{id}/reviews?fail=` | 多文档事务：写评论 + 更新评分汇总；`fail=true` 时整体回滚 | `addReview` | `add_review` |
| 评论分页 | `GET /products/{id}/reviews?page=&size=` | 评论单独一个集合，不塞进商品文档 | `listReviews` | `list_reviews` |
| 聚合 | `GET /stats/stars/{id}`、`GET /stats/categories` | `$match`、`$group`、`$unwind`、`$project` | `stars`、`categories` | `stars`、`categories` |
| 新品类 | `POST /products` | 咖啡豆直接插进来，不改任何结构；缺字段的数据被校验规则拦住 | `createProduct` | `create_product` |

用到的三个建模套路（正文 4.6.5 节有详细解释）：

- **属性模式**：各品类的属性统一存成 `attrs: [{k: "芯片", v: "麒麟 9010"}, ...]`，一个 `(category, attrs.k, attrs.v)` 索引就能支持按任意属性筛选。
- **计算模式**：`rating: {count, sum, avg}` 提前算好存在商品里，详情页不用每次去数评论。
- **子集模式**：商品文档里只嵌最新 3 条评论（`latestReviews`），完整评论在 `reviews` 集合里分页查。

## 一条命令启动

需要先安装 Docker。

```bash
docker compose up --build
```

- Java 版：http://localhost:8080
- Python 版：http://localhost:8000 （浏览器打开 http://localhost:8000/docs 可以直接点着试）
- MongoDB：`mongodb://localhost:27017/?directConnection=true`（可以用 MongoDB Compass 连上去看数据）

> **为什么 MongoDB 要带 `--replSet rs0`？** 多文档事务只能在副本集（或分片集群）上用。开发环境起一个**只有一个成员的副本集**就够了，`docker-compose.yml` 的健康检查会在第一次启动时自动执行 `rs.initiate()`。连接串里的 `directConnection=true` 表示直接连这个节点，不去按副本集成员列表找别的节点。

## 一键体验所有效果

```bash
python scripts/demo.py                         # 测 Python 版
python scripts/demo.py http://localhost:8080   # 测 Java 版
```

下面是真实运行的输出（Java 版除了第一行地址，其他完全一样）：

```text
目标服务：http://localhost:8000

================================================================
0) 建集合、建索引、加校验规则，写入商品和评论
================================================================
  商品 3000 个，评论 29966 条
  索引：{'products': ['_id_', 'category_attrs', 'sku_price'], 'reviews': ['_id_', 'product_time']}

================================================================
1) 三种商品，三种结构，放在同一个集合里
================================================================
  #1 [T恤] 安踏 T恤 1
      属性：品牌=安踏、材质=莫代尔、版型=常规 …   SKU 6 个，例如 {'skuId': 'T1-白色-M', 'color': '白色', 'size': 'M', 'price': 119, 'stock': 38}
      评分：{'count': 13, 'sum': 43, 'avg': 3.31}，嵌入最新评论 3 条
  #2 [图书] 架构入门 第2册
      属性：作者=赵六、出版社=机械工业出版社、ISBN=978-7-100002 …   SKU 2 个，例如 {'skuId': 'B2-平装', 'binding': '平装', 'price': 85, 'stock': 207}
      评分：{'count': 13, 'sum': 39, 'avg': 3.0}，嵌入最新评论 3 条
  #3 [手机] 华为 手机 3
      属性：品牌=华为、芯片=麒麟 9010、屏幕=6.4英寸 …   SKU 4 个，例如 {'skuId': 'P3-黑色-256GB', 'color': '黑色', 'storage': '256GB', 'price': 2799, 'stock': 18}
      评分：{'count': 9, 'sum': 30, 'avg': 3.33}，嵌入最新评论 3 条

================================================================
2) 按「任意属性」筛选：手机 + 芯片=麒麟 9010 + 有 SKU 不超过 3000 元
================================================================
  命中 34 个，前两个：[{'id': 3, 'name': '华为 手机 3', 'minPrice': 2799}, {'id': 87, 'name': '华为 手机 87', 'minPrice': 2099}]
  用索引：  计划 ['FETCH', 'IXSCAN category_attrs']，扫描文档 228 个
  不用索引：计划 ['COLLSCAN']，扫描文档 3000 个

================================================================
3) 发表评论：事务里写评论 + 更新评分汇总和最新评论
================================================================
  之前：评分 {'count': 9, 'sum': 30, 'avg': 3.33}
  成功提交：committed=True，评分 {'count': 10, 'sum': 35, 'avg': 3.5}，评论表里 10 条
  最新评论第一条：小王：续航很顶
  中途出错：committed=False（模拟：写完评论、更新完汇总后，程序出错了）
  回滚之后：评分 {'count': 10, 'sum': 35, 'avg': 3.5}，评论表里 10 条，两边都没变

================================================================
4) 评论分页：评论在单独的集合里，按 (productId, createdAt) 索引分页
================================================================
  商品 3 共 10 条评论，第 1 页：
    5 星  小王：续航很顶
    5 星  用户4370：会回购
    3 星  用户4603：还行吧

================================================================
5) 聚合管道
================================================================
  商品 3 各星级评论数：{'5星': 4, '4星': 1, '3星': 3, '1星': 2}
  T恤：商品 1000 个，SKU 6000 个，价格 59~249，总库存 292465
  图书：商品 1000 个，SKU 2000 个，价格 39~148，总库存 306132
  手机：商品 1000 个，SKU 4000 个，价格 1999~8899，总库存 398002

================================================================
6) 新品类：咖啡豆，不用改任何表结构
================================================================
  新增咖啡豆：200 {'inserted': 90001, 'category': '咖啡'}
  马上就能按新属性筛选：烘焙度=浅烘 且 100 元以内，命中 1 个，用的计划 ['FETCH', 'IXSCAN category_attrs']
  缺少 skus 的文档：400 文档校验失败（缺少必填字段或类型不对）：Document failed validation
  同一个 _id 再插一次：409 商品 ID 已存在
```

几个值得注意的地方：

- **第 1 步**：三种商品结构完全不同（T 恤有颜色和尺码，图书有平装和精装，手机有颜色和存储），但都在同一个 `products` 集合里，一次 `find` 就拿到详情。用 MySQL 要么建一堆表再 JOIN，要么用 EAV 表，正文 4.6.4 节有对比。
- **第 2 步**：同样的查询，用索引只看了 228 个文档，不用索引要把 3000 个全看一遍。数据量越大差距越大。注意查询里用了 `$elemMatch`，保证「芯片」和「麒麟 9010」是同一个数组元素里的。
- **第 3 步**：写评论和更新汇总在一个事务里。`fail=true` 模拟两步都写完后程序出错，结果评论表和商品汇总**都没变**。
- **第 6 步**：咖啡豆是一个全新的品类，带着全新的属性（产地、烘焙度、处理法），直接插进去，立刻就能按新属性筛选，而且用的还是原来那个索引。

## 不用 Docker，直接在本机跑

先起一个单节点副本集的 MongoDB：

```bash
docker run -d --name mongo -p 27017:27017 mongo:8.0 --replSet rs0 --bind_ip_all
docker exec mongo mongosh --quiet --eval "rs.initiate({_id: 'rs0', members: [{_id: 0, host: 'localhost:27017'}]})"
```

Python 版（Python 3.12）：

```bash
cd python
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --port 8000
```

Java 版（JDK 17 + Maven）：

```bash
cd java
mvn package -DskipTests
java -jar target/mongo-demo-1.0.0.jar      # 默认端口 8080
```

可用的环境变量：

| 变量 | 默认值 | 说明 |
| --- | --- | --- |
| `MONGO_URL` | `mongodb://localhost:27017/?directConnection=true` | 连接串 |
| `MONGO_DB` | Java `shop_java`，Python `shop_py` | 数据库名。两边用不同的库，互不影响 |
| `PORT` | `8080` | 仅 Java 版 |

## 目录结构

```text
mongodb/
├── docker-compose.yml           MongoDB（单节点副本集）+ 两个应用
├── scripts/demo.py              一键体验脚本（只用标准库）
├── java/
│   ├── pom.xml
│   ├── Dockerfile
│   └── src/main/java/com/example/mongodemo/
│       ├── MongoDemoApplication.java
│       ├── DataGenerator.java   造数据（和 Python 版同一个算法）
│       ├── MongoDemoService.java  所有演示逻辑
│       ├── ApiController.java   接口
│       └── ErrorHandler.java    错误统一返回 {"detail": ...}
└── python/
    ├── requirements.txt
    ├── Dockerfile
    └── app/
        ├── data.py              造数据
        └── main.py              所有演示逻辑和接口
```

## 动手改一改

1. 在 `/search` 里把 `$elemMatch` 去掉，改成 `{"attrs.k": "芯片", "attrs.v": "麒麟 9010"}`，再搜「品牌:小米」之类的组合，看看会不会搜出不该出现的商品。
2. 用 `?fail=true` 多发几次评论，再看 `/products/3` 的 `rating` 和 `/products/3/reviews` 的 `total` 是不是一直对得上。
3. 给咖啡加一个新的 SKU 字段（比如 `grind: "中研磨"`），看看校验规则拦不拦。再想想：哪些字段值得写进 `$jsonSchema` 的 `required`？
