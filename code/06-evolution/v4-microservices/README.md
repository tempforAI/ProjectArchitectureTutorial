# v4 拆成微服务：商品、订单、库存 + API 网关（Java + Python）

对应正文：[6.4 团队大了：拆成微服务](../../../chapters/06-evolution/04-microservices.md)

v3 是一个单体，所有模块共用一个数据库。这一版把它拆成三个服务，前面放一个网关：

```text
                      ┌──────────────┐  GET /inventory/{id}   ┌──────────────────┐
  浏览器 / 支付平台 ──▶ │   API 网关    │──▶ 商品服务 ───────────▶│                  │
                      │ 只暴露这一个端口│                        │    库存服务       │
                      │              │──▶ 订单服务 ──扣库存────▶│  （只给内部调用）   │
                      └──────────────┘     │   └─查价格─▶ 商品服务 └──────────────────┘
                             │             │
                   /products/ranking       └─ 支付后发 Kafka 消息 → 积分 / 短信 / 物流消费者
                             ▼
                      旧单体（v3，绞杀者模式：还没迁走的功能继续由它处理）
```

| 服务 | Java 端口 | Python 端口 | 自己的数据库 | 负责 |
| --- | --- | --- | --- | --- |
| 网关 gateway | 8080 | 8000 | 无 | 按路径转发、超时、请求 id；不开放 `/inventory/**` |
| 商品服务 product-service | 8081 | 8001 | `product_*` | 商品信息；详情页顺便问库存服务要库存，问不到就降级 |
| 订单服务 order-service | 8082 | 8002 | `order_*` | 下单（Saga 编排）、支付回调、Kafka 履约消费者 |
| 库存服务 inventory-service | 8083 | 8003 | `inventory_*` | 扣库存、还库存，按订单号幂等 |

和 v3 比，最大的变化有三处：

| | v3 单体 | v4 微服务 |
| --- | --- | --- |
| 下单扣库存 | 一个本地事务：插订单 + 扣库存，要么都成功要么都回滚 | 跨服务调用，没有共同的事务了。用 Saga：先插 `PENDING` 订单，调库存服务扣，成功改成 `UNPAID`；失败就调「还库存」补偿，订单改成 `CANCELLED` |
| 查商品价格 | 直接查本库 `product` 表 | 调商品服务的接口。订单服务连商品库的账号都没有 |
| 库存服务挂了 | 不存在这个问题 | 商品详情照常返回，只是 `stock` 为空；下单返回 503，订单取消 |

为了让拆分的过程看得清楚，这一版**去掉了 v2 的 Redis 缓存和 Redis 预扣**（拆完以后它们分别属于商品服务和库存服务，加回去的写法和 v2 一样），热销榜也故意**没有迁**，用来演示绞杀者模式。

## 一条命令启动

```bash
docker compose up --build java-gateway      # Java 版，网关 http://localhost:8080
docker compose up --build python-gateway    # Python 版，网关 http://localhost:8000
docker compose up --build                   # 两个版本都起（大约要 3GB 内存）
```

compose 会顺带启动 MySQL 和 Kafka。MySQL 第一次启动时执行 [mysql/init.sql](mysql/init.sql)：建 6 个库（三个服务 × 两种语言），**每个服务一个账号，只能访问自己的库**。订单服务想偷懒去 JOIN 库存表，连都连不上。

对外只暴露网关的端口。服务之间用 compose 的服务名互相访问（`http://java-inventory:8083`），这就是最简单的服务发现。生产环境换成 Nacos、Consul 或 Kubernetes 的 Service。

## 不用 Docker 运行

数据库可以不装（Java 默认 H2 内存库，Python 默认 SQLite，每个服务一个文件），但订单服务需要 Kafka：

```bash
docker compose up -d kafka        # 给宿主机的地址是 localhost:9094
```

然后开 4 个终端，各起一个服务。**先起库存，再起商品和订单，最后起网关**（顺序不对也能起来，只是前几个请求会失败）。

Java（JDK 17+，Maven 3.9）：

```bash
cd java/inventory-service && mvn spring-boot:run
cd java/product-service   && mvn spring-boot:run
cd java/order-service     && KAFKA_SERVERS=localhost:9094 mvn spring-boot:run
cd java/gateway           && mvn spring-boot:run
```

Python（3.10+，每个服务一个 `requirements.txt`）：

```bash
cd python/inventory-service && pip install -r requirements.txt && uvicorn app.main:app --port 8003
cd python/product-service   && pip install -r requirements.txt && uvicorn app.main:app --port 8001
cd python/order-service     && pip install -r requirements.txt && KAFKA_SERVERS=localhost:9094 uvicorn app.main:app --port 8002
cd python/gateway           && pip install -r requirements.txt && uvicorn app.main:app --port 8000
```

| 环境变量 | 谁用 | 默认值 | 作用 |
| --- | --- | --- | --- |
| `DB_URL` / `DB_USER` / `DB_PASSWORD` | 三个服务 | H2 / SQLite | 自己的数据库。Python 只看 `DB_URL`，账号密码写在 URL 里 |
| `PRODUCT_URL` | 订单服务、网关 | `http://localhost:8081`（Python `8001`） | 商品服务地址 |
| `INVENTORY_URL` | 商品服务、订单服务 | `http://localhost:8083`（Python `8003`） | 库存服务地址 |
| `ORDER_URL` | 网关 | `http://localhost:8082`（Python `8002`） | 订单服务地址 |
| `LEGACY_URL` | 网关 | `http://localhost:8090` | 旧单体地址，热销榜转给它 |
| `KAFKA_SERVERS`、`TOPIC_ORDER_PAID`、`GROUP_PREFIX` | 订单服务 | 同 v3 | 同 v3 |
| `PORT` | Java 四个应用 | 8080 到 8083 | 改端口用 |

## 一键体验

脚本只用 Python 标准库，所有请求都发给网关：

```bash
python scripts/demo.py                          # 默认 http://localhost:8000（Python 版）
python scripts/demo.py http://localhost:8080    # Java 版
```

Python 版（连 MySQL）的输出，Java 版的结果一样，耗时数字会不同：

```text
======== 1) 商品详情：商品服务查自己的库，再调库存服务拿库存 ========
  降噪耳机 ¥899.0 库存=50 servedBy=product-service  X-Request-Id=bf58ecb8

======== 2) 下单 → 支付 → 履约：订单服务调商品服务拿价格，调库存服务扣库存，支付后发 Kafka 消息 ========
  下单：订单号=1 状态=UNPAID 金额=¥118.0 耗时=15.7 ms（多了两次网络调用）
  支付回调：duplicate=False 耗时=12.7 ms
  履约：状态=PAID 积分=118 短信条数=1 运单号=SF1797172457087203

======== 3) 抢购：限量球鞋库存 10 双，30 个人同时下单（扣库存现在是一次跨服务调用） ========
  结果={'下单成功': 10, '库存不足': 20}  剩余库存=0

======== 4) 补偿：库存扣完以后，订单服务自己出错了（Saga 的「撤销」） ========
  下单返回 HTTP 500：模拟故障：扣完库存后订单服务出错，已调用库存服务补偿（RELEASED），订单已取消
  机械键盘库存：出错前 100 → 现在 100   ← 扣掉的 3 件已经还回去了

======== 5) 网关只开放该开放的：库存服务的接口外面访问不到 ========
  GET /inventory/1 → HTTP 404

======== 6) 绞杀者模式：还没迁走的热销榜，网关继续转给旧单体 ========
  GET /products/ranking → HTTP 502 legacy-monolith 暂时不可用   ← 旧单体没启动，所以失败；启动 v3 并设置 LEGACY_URL 就通了
```

第 6 步在 Java 版里返回 `HTTP 500`（Spring Cloud Gateway 连不上后端时的默认处理），意思一样。

> 第 2 步在 Java 版里第一次下单要两三百毫秒，是因为 JVM 刚启动，`RestClient` 和连接池都还是冷的。多跑几次就降到十几毫秒。

## 手动试试：库存服务挂了会怎样

把库存服务停掉（Ctrl+C，或者 `docker compose stop python-inventory`），再请求：

```bash
curl -s localhost:8000/products/1
# {"id":1,"name":"机械键盘","price":299.0,...,"stock":null,"stockError":"库存服务暂时不可用","servedBy":"product-service"}

curl -s -X POST localhost:8000/orders -H 'Content-Type: application/json' \
     -d '{"userId":1,"productId":1,"quantity":1}'
# {"error":"库存服务暂时不可用，订单已取消"}      HTTP 503
```

商品详情没有一起挂，只是少了库存这一项，这叫**降级**。下单是真的做不了，那就快速失败，把订单取消，别让用户一直转圈。订单服务的日志里会看到：

```text
WARNING [orders] 订单 34 扣库存出错，已补偿：FAILED（需要对账任务兜底）
```

库存服务挂着，补偿请求也发不出去。这就是 Saga 的难点：补偿也可能失败。这时只能靠定时对账任务把 `PENDING`、`CANCELLED` 的订单和库存流水对一遍。正文 6.4.7 节讲了这个代价。

## 手动试试：绞杀者模式

把 v3 当成「旧单体」启动在 8090 端口，网关就会把 `/products/ranking` 转给它：

```bash
# v3 需要 Redis 和 Kafka，先按 v3 的 README 把它们起好
cd ../v3-kafka/python && uvicorn app.main:app --port 8090      # Python 版 v3
cd ../v3-kafka/java && PORT=8090 mvn spring-boot:run            # 或者 Java 版 v3

curl -si localhost:8000/products/ranking     # HTTP 200，内容来自旧单体
```

网关日志里能看到这个请求去了哪：

```text
[5d9e45c9] GET /products/ranking -> legacy-monolith 200 82ms
```

等热销榜也迁到商品服务，只要删掉网关里 `legacy-monolith` 这条路由，前端一行代码都不用改。所有功能都迁完，旧单体就可以下线了。

## 每个请求都带着同一个 X-Request-Id

网关给每个请求生成一个短 id，放进 `X-Request-Id` 请求头传给后面的服务，响应里也带回来。查问题时，拿着这个 id 去各个服务的日志里搜，就能把一次请求经过的所有服务串起来。这是链路追踪最原始的样子，正式的做法是 OpenTelemetry + Jaeger 这类链路追踪工具，见第 4 章的[可观测性](../../../chapters/04-tools/10-observability.md)。

## 目录结构

```text
v4-microservices/
├── docker-compose.yml        MySQL、Kafka、两种语言的 4 个应用（用服务名区分）
├── mysql/init.sql            6 个库 + 3 个只能访问自己库的账号
├── scripts/demo.py           一键体验（只发请求给网关）
├── java/
│   ├── gateway/              Spring Cloud Gateway，路由全在 application.yml；RequestIdFilter 加请求 id
│   ├── product-service/      ProductController、InventoryClient（超时 + 降级）
│   ├── inventory-service/    InventoryService：deduct / release，inventory_log 按订单号幂等
│   └── order-service/
│       ├── client/           调商品服务、库存服务的客户端（RestClient，设了超时）
│       ├── order/            OrderService：Saga 编排（PENDING → 扣库存 → UNPAID / CANCELLED）
│       ├── payment/          支付回调，和 v3 一样只发消息
│       ├── event/、fulfillment/   从 v3 原样搬过来：Kafka 生产者、三个幂等消费者
│       └── common/           AdminController：重发事件、模拟物流挂掉、模拟扣库存后出错
└── python/                   和 Java 一一对应
    ├── gateway/app/main.py   几十行的简化网关：路由表、超时、请求 id
    ├── product-service/
    ├── inventory-service/
    └── order-service/app/    clients.py、orders.py（Saga）、payment.py，其余从 v3 搬来
```

看看从 v3 搬过来的代码改了多少：

```bash
diff -r ../v3-kafka/python/app/consumers.py python/order-service/app/consumers.py   # 几乎没改
diff ../v3-kafka/python/app/orders.py python/order-service/app/orders.py            # 变化最大
```
