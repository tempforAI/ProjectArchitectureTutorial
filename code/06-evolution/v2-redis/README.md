# v2 单体 + Redis：请个帮手，加个备菜台（Java + Python）

对应正文：[6.2 用户多了：加 Redis 缓存](../../../chapters/06-evolution/02-add-redis.md)

这一版就是 [v1-monolith](../v1-monolith/) 加了一个 Redis，用在三个地方：

| 用途 | Redis 数据结构 | key | 解决什么 |
| --- | --- | --- | --- |
| 商品详情缓存（Cache-Aside） | String（JSON） | `product:info:{id}`，过期 600 秒 + 0~120 秒随机数；不存在的商品缓存 60 秒空值 | 商品详情每次都查库，数据库扛不住 |
| 库存预扣（Lua 脚本） | String（数字） | `stock:{id}`，不过期 | 抢购时大量注定失败的请求挤进数据库抢行锁 |
| 热销排行 | Sorted Set | `rank:sales` | `GROUP BY` 订单表越来越慢 |

**v1 的 6 个接口一个都没变**，另外新增了几个：

| 新接口 | 作用 |
| --- | --- |
| `GET /products/{id}?nocache=true` | 绕过缓存直接查库，等于 v1 的行为，只为压测对比用 |
| `PUT /products/{id}` | 改商品名称或价格：先改数据库，再删缓存 |
| `GET /products/ranking?top=5` | 热销排行前 N 名 |
| `GET /stats` | 计数器：数据库被查了几次商品详情、几个下单请求被 Redis 直接挡掉 |

和 v1 对比改了哪些地方：

```bash
diff -r ../v1-monolith/python/app python/app
diff -r ../v1-monolith/java/src java/src
```

## 一条命令启动

```bash
docker compose up --build
```

会启动 MySQL、Redis、Java 版（http://localhost:8080）和 Python 版（http://localhost:8000，接口文档在 http://localhost:8000/docs）。
两个版本用 MySQL 里的 `shop_java`、`shop_python` 两个库，用 Redis 的 0 号库、1 号库，互不影响。

## 不用 Docker 运行应用

数据库仍然可以不装（Java 默认 H2 内存库，Python 默认 SQLite 文件），但**需要一个 Redis**：

```bash
docker run -d --name redis -p 6379:6379 redis:7.4-alpine

# Java（JDK 17+，Maven 3.9）。可用 REDIS_HOST、REDIS_PORT、REDIS_DB 改 Redis 地址
cd java && mvn spring-boot:run

# Python（3.10+）。可用 REDIS_URL 改 Redis 地址，默认 redis://localhost:6379/1
cd python && pip install -r requirements.txt && uvicorn app.main:app --port 8000
```

> 示例启动时会用数据库里的库存覆盖 Redis 里的 `stock:*`，方便反复体验。多实例的生产环境不能这么做，原因见正文 6.2.5 节。

## 一键体验

```bash
python scripts/demo.py                         # 测 Python 版
python scripts/demo.py http://localhost:8080   # 测 Java 版
```

实测输出（Python 版 + SQLite；Java 版 + H2 的结果一样）：

```
======== 1) 商品详情：第一次查数据库，之后命中缓存 ========
  第 1 次：降噪耳机 库存=50 来源=db     耗时=43.4 ms
  第 2 次：降噪耳机 库存=50 来源=cache  耗时=0.3 ms
  第 3 次：降噪耳机 库存=50 来源=cache  耗时=0.2 ms

======== 2) 查一个不存在的商品：第二次命中「空值缓存」（防穿透） ========
  第 1 次：HTTP 404 商品不存在
  第 2 次：HTTP 404 商品不存在

======== 3) 改价格：先改数据库，再删缓存 ========
  改价前 ¥59.0（db） → 改价后第 1 次 ¥49.0（db） → 第 2 次（cache）

======== 4) 下单 + 支付，热销排行榜实时更新（Redis Sorted Set） ========
  第 1 名  保温杯    已售 5
  第 2 名  双肩包    已售 3
  第 3 名  机械键盘   已售 3
  第 4 名  降噪耳机   已售 1

======== 5) 抢购：限量球鞋库存 10 双，30 个人同时下单（Redis 预扣挡在数据库前面） ========
  结果={'下单成功': 10, '库存不足': 20}  剩余库存=0
  其中被 Redis 直接挡掉、没碰数据库的请求：20 个

======== 6) 计数器 ========
  {'dbDetailQueries': 7, 'ordersRejectedByRedis': 20}
```

## 压测对比

```bash
python scripts/bench.py http://localhost:8000 "/products/1?nocache=true" 50 10   # 不走缓存（v1 的行为）
python scripts/bench.py http://localhost:8000 /products/1 50 10                  # 走缓存
```

50 并发、10 秒，在一台同时跑着别的任务的 4 核机器上实测：

| 版本 | 场景 | QPS | 平均 | P50 | P95 | P99 |
| --- | --- | --- | --- | --- | --- | --- |
| Java | 不走缓存 | 319 | 157.4 ms | 156.0 ms | 176.4 ms | 187.3 ms |
| Java | 走缓存 | 2527 | 19.8 ms | 17.2 ms | 41.5 ms | 61.4 ms |
| Python | 不走缓存 | 319 | 157.8 ms | 157.8 ms | 244.0 ms | 261.7 ms |
| Python | 走缓存 | 1596 | 31.3 ms | 28.8 ms | 55.1 ms | 94.6 ms |

不走缓存时卡在模拟的数据库上限（同时 10 个查询，每个 30 毫秒，约 333 QPS）。走缓存时 `GET /stats` 里的 `dbDetailQueries` 一次都不涨，瓶颈移到了应用和压测脚本自己身上。

## 手动看看 Redis 里有什么

```bash
docker compose exec redis redis-cli -n 1       # Python 版用 1 号库，Java 版用 0 号库
> KEYS *
> TTL product:info:1
> GET stock:5
> ZREVRANGE rank:sales 0 4 WITHSCORES
```

## 目录结构（只列出和 v1 不同的）

```
v2-redis/
├── docker-compose.yml                  # 新增 redis 服务
├── scripts/demo.py  scripts/bench.py   # 体验脚本、压测脚本
├── java/src/main/java/com/example/shop/
│   ├── catalog/ProductCacheService.java    # 新增：Cache-Aside、空值缓存、随机过期
│   ├── catalog/ProductService.java         # 改动：detail() 走缓存，update() 先改库再删缓存
│   ├── inventory/RedisStockService.java    # 新增：Lua 预扣、补偿、预热
│   ├── inventory/StockWarmup.java          # 新增：启动时把库存写进 Redis
│   ├── ranking/RankingService.java         # 新增：ZINCRBY / ZREVRANGE
│   ├── order/OrderService.java             # 改动：先 Redis 预扣，数据库失败就补偿
│   └── common/StatsController.java         # 新增：GET /stats
└── python/app/
    ├── rds.py  product_cache.py  redis_stock.py  ranking.py    # 和 Java 一一对应
    └── catalog.py  orders.py  payment.py  main.py              # 改动的地方同上
```
