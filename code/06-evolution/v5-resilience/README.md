# v5 大促来了：限流、熔断、降级、秒杀（Java + Python）

对应正文：[6.5 大促来了：限流、熔断、降级](../../../chapters/06-evolution/05-big-sale.md)

这一版在 [v4-microservices](../v4-microservices/) 的基础上，给系统装了四道「保险丝」：

| 保险丝 | 装在哪 | 怎么做 | 保护谁 |
| --- | --- | --- | --- |
| **限流** | 网关 | Redis 令牌桶：普通下单每秒 20 个令牌、最多攒 40 个；拿不到令牌直接返回 429 | 订单服务、库存服务不被瞬间流量冲垮 |
| **熔断** | 商品服务调库存、调推荐；订单服务调库存 | 最近 10 次里失败或慢调用过半就「跳闸」，5 秒内直接走降级，不再请求对方 | 调用方自己不被拖死（防雪崩） |
| **降级** | 商品详情 | 库存拿不到就显示「暂时无法获取」；推荐拿不到就返回写死的默认热门 | 核心功能（看商品、下单）不受非核心功能影响 |
| **秒杀** | 订单服务 | Redis Lua 脚本预扣名额 → 发 Kafka → 消费者按数据库的节奏建单 | 数据库不被几千个同时抢一行库存的请求压垮 |

| 服务 | Java 端口 | Python 端口 | 和 v4 比 |
| --- | --- | --- | --- |
| 网关 gateway | 8080 | 8000 | 加了限流（Java 用 Spring Cloud Gateway 自带的 `RequestRateLimiter`，Python 手写同样的 Lua 令牌桶） |
| 商品服务 product-service | 8081 | 8001 | 调库存、调推荐都加了熔断和降级（Java 用 **Resilience4j**，Python 手写一个同规则的熔断器） |
| 订单服务 order-service | 8082 | 8002 | 扣库存加了熔断；新增秒杀接口和落库消费者 |
| 库存服务 inventory-service | 8083 | 8003 | 加了故障注入接口 `/chaos`，可以让它变慢或报错 |
| 推荐服务 recommendation-service | 8084 | 8004 | **新增**。非核心依赖，同样有 `/chaos` |

新增的接口（都经过网关）：

| 接口 | 作用 |
| --- | --- |
| `POST /admin/seckill/{productId}/warmup` | 秒杀开始前预热：从库存服务读出库存，放进 Redis 当名额 |
| `POST /seckill/orders` `{"userId":1,"productId":6}` | 抢购。抢到返回 **202** 和请求号，订单在后台生成；抢光了 409 |
| `GET /seckill/requests/{requestId}` | 拿请求号查结果：`QUEUED`（排队中）或订单状态 |
| `POST /chaos/inventory?latencyMs=2000&fail=false` | 故障注入：让库存服务每个请求卡 2 秒（或直接报错） |
| `POST /chaos/recommendation?latencyMs=1500` | 故障注入：让推荐服务变慢 |
| `GET /stats` | 多了秒杀计数和订单服务里熔断器的状态 |

> `/chaos` 和 `/admin` 只为演示才通过网关开放。生产环境绝对不能这样暴露。

商品详情现在多了几个字段：

```json
{"id":2,"name":"降噪耳机","price":899.0,"stock":50,
 "recommendations":["机械键盘","保温杯"],"recommendationSource":"recommendation-service",
 "breakers":{"inventory":"CLOSED","recommendation":"CLOSED"},"servedBy":"product-service"}
```

## 一条命令启动

```bash
docker compose up --build python-gateway    # Python 版，网关 http://localhost:8000
docker compose up --build java-gateway      # Java 版，网关 http://localhost:8080
```

比 v4 多起了一个 Redis 和推荐服务。Java 版和 Python 版共用 Redis，分别用 0 号库和 1 号库。

## 不用 Docker 运行

```bash
docker compose up -d redis kafka     # Redis 在 localhost:6379，Kafka 给宿主机的地址是 localhost:9094
```

然后和 v4 一样，每个服务一个终端（多了推荐服务）。Java：`cd java/xxx && mvn spring-boot:run`，订单服务加 `KAFKA_SERVERS=localhost:9094`。Python：

```bash
cd python/recommendation-service && pip install -r requirements.txt && uvicorn app.main:app --port 8004
# 其余四个和 v4 相同，订单服务额外需要 Redis（默认 redis://localhost:6379/0）
```

| v5 新增的环境变量 | 谁用 | 默认值 | 作用 |
| --- | --- | --- | --- |
| `RECOMMENDATION_URL` | 商品服务、网关 | `http://localhost:8084`（Python `8004`） | 推荐服务地址 |
| `INVENTORY_URL` | 网关 | `http://localhost:8083`（Python `8003`） | 只给 `/chaos/inventory` 用 |
| `ORDER_RATE` / `ORDER_BURST` | 网关 | 20 / 40 | 普通下单的令牌桶：每秒补多少、最多攒多少 |
| `SECKILL_RATE` / `SECKILL_BURST` | 网关 | 500 / 1000 | 秒杀接口的令牌桶 |
| `REDIS_HOST` `REDIS_PORT` `REDIS_DB` | Java 网关、订单服务 | localhost / 6379 / 0 | Redis 地址 |
| `REDIS_URL` | Python 网关、订单服务 | `redis://localhost:6379/0` | Redis 地址 |
| `TOPIC_SECKILL` | 订单服务 | `seckill-order` | 秒杀订单的 Kafka 主题 |

熔断器的参数写在 `java/product-service/src/main/resources/application.yml`（`resilience4j.circuitbreaker`）和 `python/product-service/app/breaker.py` 里，两边一样。

## 压测演示

脚本只用 Python 标准库，所有请求都发给网关，大约跑 40 秒：

```bash
python scripts/loadtest.py                         # Python 版
python scripts/loadtest.py http://localhost:8080   # Java 版
```

Python 版（连 MySQL）的输出：

```text
======== 1) 限流：200 个下单请求同时打进来（网关令牌桶：每秒 20 个，最多攒 40 个） ========
  状态码分布：{200: 47, 429: 153}   （200 = 下单成功，429 = 被网关挡回）
  放进去的请求平均耗时 300.7 ms；被挡回的平均 30.4 ms   ← 被挡的请求根本没到订单服务

======== 2) 熔断：库存服务变慢（每个请求卡 2 秒），连续打开 12 次商品详情 ========
  第  1 次   814.5 ms  库存=None  库存服务暂时不可用      熔断器=CLOSED
  第  2 次   813.1 ms  库存=None  库存服务暂时不可用      熔断器=CLOSED
  第  3 次   812.1 ms  库存=None  库存服务暂时不可用      熔断器=CLOSED
  第  4 次   811.2 ms  库存=None  库存服务暂时不可用      熔断器=CLOSED
  第  5 次   811.1 ms  库存=None  库存服务暂时不可用      熔断器=OPEN
  第  6 次     8.9 ms  库存=None  库存服务熔断中，直接降级   熔断器=OPEN
  第  7 次     8.2 ms  库存=None  库存服务熔断中，直接降级   熔断器=OPEN
  第  8 次     7.5 ms  库存=None  库存服务熔断中，直接降级   熔断器=OPEN
  第  9 次     7.6 ms  库存=None  库存服务熔断中，直接降级   熔断器=OPEN
  第 10 次     6.9 ms  库存=None  库存服务熔断中，直接降级   熔断器=OPEN
  第 11 次    10.5 ms  库存=None  库存服务熔断中，直接降级   熔断器=OPEN
  第 12 次     7.4 ms  库存=None  库存服务熔断中，直接降级   熔断器=OPEN
  库存服务恢复，等 5 秒（熔断器打开的时长），再请求 3 次：
  恢复后第 1 次   16.1 ms  库存=100  熔断器=HALF_OPEN
  恢复后第 2 次    9.8 ms  库存=100  熔断器=CLOSED
  恢复后第 3 次    9.3 ms  库存=100  熔断器=CLOSED

======== 3) 降级：推荐服务变慢（每个请求卡 1.5 秒），商品详情还快吗 ========
  第 1 次  309.5 ms  推荐来源=fallback               推荐=['机械键盘', '保温杯']  熔断器=CLOSED
  第 2 次  314.5 ms  推荐来源=fallback               推荐=['机械键盘', '保温杯']  熔断器=CLOSED
  第 3 次  310.6 ms  推荐来源=fallback               推荐=['机械键盘', '保温杯']  熔断器=CLOSED
  第 4 次  309.7 ms  推荐来源=fallback               推荐=['机械键盘', '保温杯']  熔断器=CLOSED
  第 5 次  310.3 ms  推荐来源=fallback               推荐=['机械键盘', '保温杯']  熔断器=OPEN
  第 6 次    7.8 ms  推荐来源=fallback               推荐=['机械键盘', '保温杯']  熔断器=OPEN
  第 7 次    6.7 ms  推荐来源=fallback               推荐=['机械键盘', '保温杯']  熔断器=OPEN
  第 8 次    6.5 ms  推荐来源=fallback               推荐=['机械键盘', '保温杯']  熔断器=OPEN

======== 4) 秒杀：1000 个人抢 50 个限量手办（Redis 预扣名额 + Kafka 异步建单） ========
  预热：Redis 里放进 50 个名额
  结果：{'抢到': 50, '已抢光': 950}
  1000 个请求总共 2.58 秒，单个请求平均 244.5 ms，P99 444.1 ms
  后台消费者按自己的节奏建单：50 / 50 单已落库，用时 2.6 秒
  随便查一个抢到的人：{'requestId': 1, 'status': 'UNPAID', 'orderId': 48}
  库存服务里手办的库存：0   ← 一个不多卖
```

怎么看这份输出：

- **第 1 步**：200 个请求只放进去 47 个（桶里攒的 40 个，加上这半秒里新补的），其余 153 个在网关就被挡回，平均 30 毫秒。被挡的人看到「请求太多，请稍后再试」，总比整个系统挂掉、谁都下不了单好。
- **第 2 步**：前 5 次每次白等 0.8 秒（读超时）。最近 5 次全失败，熔断器打开，之后每次只要几毫秒，**根本不再去请求库存服务**。库存服务恢复后，等满 5 秒，第一个请求作为「试探」放过去（HALF_OPEN），试探成功就恢复正常（CLOSED）。
- **第 3 步**：推荐服务卡 1.5 秒，但商品详情只多等 0.3 秒（推荐的超时），而且推荐位换成了默认热门。5 次以后推荐的熔断器也打开了，详情页回到几毫秒。**非核心功能出问题，核心功能几乎无感。**
- **第 4 步**：1000 个人抢 50 个，正好 50 个抢到，库存最后是 0，一个不多卖。数据库只承受了 50 次写入，而不是 1000 次争抢同一行。

> Java 版的数字会不一样：JVM 刚启动时 JIT 还没预热，第一次跑第 1 步、第 4 步会慢不少，再跑一次就正常了。熔断器第几次打开也可能差一两次：Resilience4j 的滑动窗口里如果还留着之前成功的调用，失败率会被摊薄。

## 自己再试试

```bash
# 让库存服务直接报错，然后下单：前 5 次返回 503「库存服务暂时不可用，订单已取消」，
# 之后熔断器打开，返回 503「库存服务熔断中，订单已取消，请稍后再试」，这时请求已经不再发给库存服务
curl -X POST "localhost:8000/chaos/inventory?fail=true"
for i in $(seq 1 8); do curl -s -X POST localhost:8000/orders -H 'Content-Type: application/json' \
  -d '{"userId":1,"productId":1,"quantity":1}'; echo; done
curl -s localhost:8000/stats      # breakers.inventory 是 OPEN
curl -X POST "localhost:8000/chaos/inventory?fail=false"

# 同一个人抢两次秒杀
curl -X POST localhost:8000/admin/seckill/6/warmup
curl -s -X POST localhost:8000/seckill/orders -H 'Content-Type: application/json' -d '{"userId":1,"productId":6}'
curl -s -X POST localhost:8000/seckill/orders -H 'Content-Type: application/json' -d '{"userId":1,"productId":6}'
# 第二次：{"error":"每人限购一件，你已经抢到过了"}
```

## 目录结构（只列出和 v4 不同的）

```text
v5-resilience/
├── docker-compose.yml               多了 redis、java-recommendation、python-recommendation
├── scripts/loadtest.py              压测演示（替代 v4 的 demo.py）
├── java/
│   ├── gateway/                     application.yml：order-create、seckill 两条限流路由；RateLimitConfig 定义按什么分桶
│   ├── product-service/             InventoryClient、RecommendationClient：Resilience4j 熔断 + 降级
│   ├── order-service/
│   │   ├── client/InventoryClient   扣库存加熔断；BreakerOpenException
│   │   └── seckill/                 SeckillService（Lua 预扣、发 Kafka、落库）、SeckillController
│   ├── inventory-service/           Chaos：故障注入
│   └── recommendation-service/      新增
└── python/
    ├── gateway/app/main.py          Route 加了 rate / burst；Lua 令牌桶
    ├── product-service/app/breaker.py   手写熔断器（order-service 里有一份相同的）
    ├── order-service/app/seckill.py     秒杀
    ├── inventory-service/app/chaos.py   故障注入
    └── recommendation-service/          新增
```
