# Redis 实战范例（Java + Python）

对应正文：[第 4 章 4.1 Redis](../../../chapters/04-tools/01-redis.md)

同一套接口，分别用 **Java（Spring Boot 3）** 和 **Python（FastAPI）** 实现，演示 Redis 最常用的五种用法：

| 用法 | 接口 | 用到的 Redis 能力 | Java 代码 | Python 代码 |
| --- | --- | --- | --- | --- |
| 缓存（防穿透、击穿、雪崩） | `GET /products/{id}` | String + 过期时间 + `SET NX` | `ProductCacheService.java` | `main.py` 第 1 部分 |
| 更新数据并删缓存 | `PUT /products/{id}` | `DEL` | `ProductCacheService.java` | `main.py` 第 1 部分 |
| 浏览计数 + 排行榜 | `POST /products/{id}/view`、`GET /ranking` | `INCR`、Sorted Set | `RankingService.java` | `main.py` 第 2 部分 |
| 秒杀扣库存 | `POST /seckill/{id}?userId=...` | Lua 脚本、Set | `SeckillService.java` | `main.py` 第 3 部分 |
| 分布式锁（防重复支付） | `POST /orders/{id}/pay` | `SET NX PX` + Lua 解锁 | `RedisLock.java`、`OrderPayService.java` | `main.py` 第 4 部分 |
| 限流 | `GET /limited` | `INCR` + `EXPIRE` | `RateLimiter.java` | `main.py` 第 5 部分 |

为了让效果看得见，范例里的「数据库」是一个故意很慢的内存数据（每次查询 200 毫秒），并统计被查询的次数（`GET /stats`）。这样你能直接看到加缓存前后的差别。第 6 章的贯穿实战会换成真正的 MySQL。

## 一条命令启动

需要先安装 Docker。

```bash
docker compose up --build
```

第一次会下载镜像、编译 Java 项目，需要几分钟。看到两个应用都启动后：

- Java 版：http://localhost:8080
- Python 版：http://localhost:8000 （浏览器打开 http://localhost:8000/docs 可以直接在网页上点着试每个接口）

## 一键体验所有效果

再开一个终端，运行体验脚本（只用 Python 标准库，不需要装任何东西）：

```bash
python scripts/demo.py                         # 测 Python 版
python scripts/demo.py http://localhost:8080   # 测 Java 版
```

你会看到类似这样的输出：

```
1) 缓存：第一次查数据库（慢），第二次查缓存（快）
第 1 次：来源=db             耗时=201.8 ms
第 2 次：来源=cache          耗时=0.2 ms

3) 缓存击穿：缓存刚失效时，100 个请求同时涌进来
[不加互斥锁] 数据库被查询 100 次，来源分布：{'db': 100}
[加互斥锁  ] 数据库被查询   1 次，来源分布：{'db': 1, 'cache(waited)': 99}

5) 秒杀：库存 10 件，50 个用户同时抢（其中有人重复点）
结果统计：{'抢购成功': 10, '已售罄': 30, '每人限购一件，你已经买过了': 10}
剩余库存：0（不会出现负数，也不会超卖）

6) 分布式锁：同一个订单同时点了 3 次「支付」
HTTP 200：支付成功
HTTP 409：这个订单正在支付中，请勿重复提交
HTTP 409：这个订单正在支付中，请勿重复提交
```

## 手动试一试

```bash
# 查商品（看返回里的 source 和 costMs）
curl http://localhost:8000/products/1

# 不存在的商品：第二次会命中「空值缓存」
curl http://localhost:8000/products/999

# 改价格：先改数据库再删缓存，下一次查询会拿到新价格
curl -X PUT http://localhost:8000/products/1 -H "Content-Type: application/json" -d '{"name":"新名字","price":1.5}'

# 进 Redis 里看看都存了什么
docker compose exec redis redis-cli
> KEYS *
> GET product:1
> TTL product:1
> ZREVRANGE ranking:views 0 4 WITHSCORES
```

## 不用 Docker 运行

先自己启动一个 Redis（端口 6379），然后：

```bash
# Python（3.10+）
cd python
pip install -r requirements.txt
uvicorn app.main:app --port 8000

# Java（JDK 17+，Maven 3.9）
cd java
mvn spring-boot:run
```

## 目录结构

```
redis/
├── docker-compose.yml          # Redis + Java 版 + Python 版
├── scripts/demo.py             # 一键体验脚本
├── java/                       # Spring Boot 3
│   ├── pom.xml
│   └── src/main/java/com/example/redisdemo/
│       ├── ProductCacheService.java   # 缓存 + 三大问题
│       ├── RedisLock.java             # 分布式锁
│       ├── SeckillService.java        # 秒杀 Lua 脚本
│       ├── RankingService.java        # 计数器 + 排行榜
│       ├── RateLimiter.java           # 限流
│       ├── OrderPayService.java       # 用锁防重复支付
│       ├── SlowDatabase.java          # 模拟的慢数据库
│       └── ApiController.java         # 所有 HTTP 接口
└── python/                     # FastAPI
    ├── requirements.txt
    └── app/
        ├── main.py             # 所有功能都在这里，按 1~5 分段
        └── slow_db.py          # 模拟的慢数据库
```
