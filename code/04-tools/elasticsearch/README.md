# Elasticsearch 实战范例（Java + Python）

对应正文：[第 4 章 4.5 Elasticsearch](../../../chapters/04-tools/05-elasticsearch.md)

同一套接口，分别用 **Java（Spring Boot 3 + Elasticsearch 官方 Java 客户端）** 和 **Python（FastAPI + elasticsearch-py）** 实现。两边用同一个算法造数据，所以结果一模一样，可以对照着看。

| 演示点 | 接口 | 看什么 | Java 代码 | Python 代码 |
| --- | --- | --- | --- | --- |
| 建库造数据 | `POST /setup` | 主库写 2 万个商品，批量写入 ES；索引通过**别名**访问 | `SyncService.setup`、`EsService.buildIndex` | `main.py` 的 `setup`、`build_index` |
| 分词 | `GET /analyze?text=...` | `standard` 和 `cjk` 两种分词器把中文切成了什么 | `EsService.analyze` | `main.py` 的 `analyze` |
| 商品搜索 | `GET /search?q=&brand=&min_price=&max_price=&sort=` | 全文匹配、过滤、排序、聚合（品牌筛选、价格区间）、高亮 | `EsService.search` | `main.py` 的 `search` |
| LIKE 对比 | `GET /compare?q=...` | 同一个词，数据库 `LIKE '%词%'` 和 ES 的差别 | `ApiController.compare` | `main.py` 的 `compare` |
| 数据同步 | `PUT /products/{id}/price?price=&mode=dual\|dual_fail\|outbox`、`GET /products/{id}` | 双写、双写失败、发件箱异步同步，主库和 ES 是否一致 | `SyncService` | `main.py` 的 `update_price`、`outbox_worker` |
| 全量重建 | `POST /reindex` | 从主库建新索引，别名原子切换，修复不一致 | `SyncService.reindex` | `main.py` 的 `reindex` |

> **主库为什么是 SQLite？** 为了让这个例子只依赖一个 ES 容器（ES 本身就要占几百 MB 内存），「主库」用 SQLite 文件代替 MySQL。同步的写法（双写、发件箱表、按主键读最新数据写 ES、全量重建）和用 MySQL 时完全一样，换成 MySQL 只要改连接配置。

## 一条命令启动

需要先安装 Docker，并且给 Docker 至少 2GB 内存。

```bash
docker compose up --build
```

ES 启动要几十秒，等两个应用都启动后：

- Java 版：http://localhost:8080
- Python 版：http://localhost:8000 （浏览器打开 http://localhost:8000/docs 可以直接点着试）
- ES 本身：http://localhost:9200

> 在 Linux 上如果 ES 启动报 `max virtual memory areas vm.max_map_count [65530] is too low`，执行 `sudo sysctl -w vm.max_map_count=262144` 再启动。

## 一键体验所有效果

```bash
python scripts/demo.py                         # 测 Python 版
python scripts/demo.py http://localhost:8080   # 测 Java 版
```

实际运行的输出（Python 版。Java 版除了索引名前缀是 `java-`、耗时不同，其他完全一样）：

```
目标服务：http://localhost:8000

================================================================
0) 建库造数据：主库写 2 万个商品，再批量写进 ES
================================================================
  主库 20000 个商品，ES 索引 py-products_v1（别名 py-products）写入 20000 个，用时 4.3 秒

================================================================
1) 分词：倒排索引里存的是「词」，切词的方式决定了能搜到什么
================================================================
  原文：华为无线蓝牙耳机
  standard 分词器（按单字切）：['华', '为', '无', '线', '蓝', '牙', '耳', '机']
  cjk 分词器（两两相连切）：  ['华为', '为无', '无线', '线蓝', '蓝牙', '牙耳', '耳机']

================================================================
2) 同一个关键词，数据库 LIKE vs ES
================================================================
  搜「降噪耳机」
    LIKE：命中     0 条，前几条：[]
    ES  ：命中  2662 条，前几条：['华为 FreeBuds 4 【降噪】蓝牙【耳机】 入耳式', '华为 FreeBuds 4 【降噪】蓝牙【耳机】 入耳式']
  搜「华为 蓝牙耳机」
    LIKE：命中     0 条，前几条：[]
    ES  ：命中  4000 条，前几条：['【华为】 FreeBuds 4 降噪【蓝牙耳机】 入耳式', '【华为】 FreeBuds 4 降噪【蓝牙耳机】 入耳式']
  搜「机械键盘」
    LIKE：命中  2697 条，前几条：['樱桃 MX 8 机械键盘 87键 RGB背光 游戏', '雷蛇 黑寡妇 9 机械键盘 87键 RGB背光 游戏']
    ES  ：命中  2697 条，前几条：['达尔优 A 2 【机械键盘】 87键 RGB背光 游戏', '小米 悦米 8 【机械键盘】 87键 RGB背光 游戏']

================================================================
3) 商品搜索：关键词 + 品牌 + 价格区间 + 排序 + 聚合 + 高亮
================================================================
  搜「蓝牙耳机」，只看华为，500 元以内，价格从低到高：共 167 个，ES 耗时 83 ms
    #2155   ¥100.0   销量 24461  华为 FreeBuds 1 降噪【蓝牙耳机】 入耳式
    #13165  ¥102.0   销量 49422  华为 FreeBuds 6 【蓝牙耳机】 运动跑步 超长续航
    #6475   ¥106.0   销量 32192  华为 FreeBuds 3 真无线【蓝牙耳机】 主动降噪
  左侧品牌筛选（聚合，不受「华为」条件影响）：{'Apple': 170, '漫步者': 168, '索尼': 168, '华为': 167, '小米': 155}
  价格区间（聚合）：{'*-200.0': 198, '200.0-1000.0': 630, '1000.0-*': 0}

================================================================
4) 数据同步：改价格之后，ES 里的价格跟上了吗？
================================================================
  商品 #5 当前：主库 ¥397.0，ES ¥397.0
  [dual     ] 改成 ¥299：主库 已提交，ES 已写入
              马上查：主库 ¥299.0，ES ¥299.0，一致=True，发件箱待同步 0 条
  [dual_fail] 改成 ¥199：主库 已提交，ES 写入失败（模拟），数据不一致了
              马上查：主库 ¥199.0，ES ¥299.0，一致=False，发件箱待同步 0 条
  [outbox   ] 改成 ¥99：主库 已提交（并记下一条待同步），ES 由后台同步线程稍后写入
              马上查：主库 ¥99.0，ES ¥299.0，一致=False，发件箱待同步 1 条
              1.5 秒后：主库 ¥99.0，ES ¥99.0，一致=True

================================================================
5) 双写失败留下的不一致，怎么修？全量重建 + 别名切换
================================================================
  商品 #6 双写失败后：{'id': 6, 'dbPrice': 1.0, 'esPrice': 877.0, 'consistent': False, 'outboxPending': 0}
  重建：py-products_v1 → py-products_v2，写入 20000 个，用时 3.8 秒，别名原子切换，搜索不中断
  商品 #6 重建后：{'id': 6, 'dbPrice': 1.0, 'esPrice': 1.0, 'consistent': True, 'outboxPending': 0}
```

几个要点：

- **分词**：`standard` 把中文切成单字，「华为」变成「华」「为」两个毫无关系的字；`cjk` 切成两两相连的「二元组」，能搜，但会产生「为无」「线蓝」这样没意义的词。真实项目用 **IK 分词器**（见正文），它按词典切出「华为」「无线」「蓝牙」「耳机」。
- **LIKE vs ES**：「降噪耳机」在标题里没有原样连续出现，`LIKE` 一条都搜不到；ES 按词匹配，能搜到并且按相关度排好序。关键词原样出现时（「机械键盘」）两边数量一样，但 `LIKE` 没有相关度，`%` 开头也用不上索引，数据一多就慢。
- **聚合**：品牌条件放在 `post_filter` 里，所以选了「华为」之后，左侧的品牌列表依然显示每个品牌有多少个商品，这是电商筛选栏的标准做法。
- **同步**：双写在 ES 失败时会留下不一致，而且没人知道；发件箱和业务数据在同一个事务里，ES 暂时失败也只是「晚一点」，后台线程会一直重试。
- **别名**：业务代码只认别名 `py-products`，重建时建一个新索引 `py-products_v2`，建好后一个请求把别名切过去，搜索不中断。

## 手动试一试

```bash
# 换个词看看分词结果
curl "http://localhost:8000/analyze?text=小米氮化镓充电器"

# 搜索：价格 100 到 300，按销量排序
curl "http://localhost:8000/search?q=充电器&min_price=100&max_price=300&sort=sales"

# 直接问 ES：看看索引和别名
curl "http://localhost:9200/_cat/indices?v"
curl "http://localhost:9200/_cat/aliases?v"

# 直接问 ES：看看一个查询是怎么打分的（explain）
curl -H 'Content-Type: application/json' "http://localhost:9200/py-products/_search?explain=true&size=1" \
     -d '{"query": {"match": {"title": "降噪耳机"}}}'
```

## 不用 Docker 运行应用

先只启动 ES（`docker compose up elasticsearch`），然后：

```bash
# Python（3.10+）
cd python
pip install -r requirements.txt
uvicorn app.main:app --port 8000

# Java（JDK 17+，Maven 3.9）
cd java
mvn spring-boot:run
```

环境变量：`ES_URL`（默认 `http://localhost:9200`）、`INDEX_ALIAS`（索引别名）、`DB_PATH`（SQLite 文件路径）；Java 版还支持 `PORT`。

## 目录结构

```
elasticsearch/
├── docker-compose.yml           # ES（单节点，堆内存 512MB）+ Java 版 + Python 版
├── scripts/demo.py              # 一键体验脚本
├── java/                        # Spring Boot 3 + elasticsearch-java + JdbcTemplate
│   └── src/main/java/com/example/esdemo/
│       ├── DataGenerator.java   # 造数据（和 Python 版同一个算法）
│       ├── ProductRepository.java # 主库读写
│       ├── EsService.java       # 建索引、批量写入、分词、搜索
│       ├── SyncService.java     # 双写、发件箱同步、全量重建
│       └── ApiController.java   # 所有 HTTP 接口
└── python/                      # FastAPI + elasticsearch-py
    └── app/
        ├── data.py              # 造数据
        └── main.py              # 其他所有代码
```

## IK 分词器、Canal、Debezium 呢？

- **IK 分词器**是第三方插件，要在 ES 镜像里额外安装，并且插件版本必须和 ES 版本完全一致。为了让例子一条命令就能跑，这里用 ES 自带的 `cjk` 分词器演示原理，正文讲了 IK 的安装和用法。
- **Canal / Debezium** 读取 MySQL 的 binlog 做同步，至少需要 MySQL + Canal（或 Kafka Connect + Debezium）+ ES 几个组件。正文用图和配置讲清楚了原理；例子里的「发件箱 + 后台同步线程」是同一个思路的简化版：业务只管写数据库，同步程序负责把变更搬到 ES。
