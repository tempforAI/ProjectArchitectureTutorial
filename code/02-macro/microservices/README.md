# 微服务范例：网关 + 订单服务 + 库存服务（Java + Python）

对应正文：[第 2 章 2.6 微服务](../../../chapters/02-macro/06-microservices.md)

把一个电商下单功能拆成三个**独立部署**的程序，每个业务服务有**自己的数据库**，服务之间只通过 **HTTP 接口**说话：

```
                 ┌──────────────┐  HTTP   ┌──────────────┐  HTTP   ┌──────────────────┐
  浏览器 / App ─→ │   API 网关    │ ──────→ │   订单服务    │ ──────→ │    库存服务       │
                 │  :8080       │         │   :8081      │         │    :8082         │
                 └──────────────┘         └──────┬───────┘         └────────┬─────────┘
                    路由、请求编号                 │                          │
                                           ┌──────▼───────┐          ┌───────▼────────┐
                                           │  order_db     │          │  inventory_db  │
                                           │ （PostgreSQL）│          │ （PostgreSQL） │
                                           └──────────────┘          └────────────────┘
```

| 服务 | 做什么 | Java 实现 | Python 实现 |
| --- | --- | --- | --- |
| 网关 gateway | 统一入口；按路径转发（`/api/orders/**` → 订单服务，`/api/inventory/**` → 库存服务）；给每个请求编号 `X-Request-Id` | **Spring Cloud Gateway**，路由写在 `application.yml`，外加一个 `RequestIdFilter` | 几十行 FastAPI + httpx 写的迷你网关，演示网关原理（生产用 Nginx / Kong / APISIX） |
| 订单服务 order-service | 下单：先远程调用库存服务预留库存，再存自己的订单表；失败时做补偿 | Spring Boot + `RestClient` + `JdbcClient` | FastAPI + httpx + psycopg |
| 库存服务 inventory-service | 查库存、预留库存（幂等）、释放库存；带「故障注入」开关 | Spring Boot + `JdbcClient` | FastAPI + psycopg |

两种语言的**接口完全一样**，所以同一个体验脚本能测两个版本，甚至可以混搭（比如 Java 订单服务调用 Python 库存服务），这正是「服务之间只靠接口合同说话」的好处。

## 一条命令启动

需要先安装 Docker。Java 版和 Python 版用同一组端口，选一个启动：

```bash
docker compose --profile java up --build      # Java 版
# 或者
docker compose --profile python up --build    # Python 版
```

第一次会下载镜像、编译，需要几分钟。

## 一键体验

再开一个终端（只用 Python 标准库）：

```bash
python scripts/demo.py
```

实测输出（Java 版，Python 版只有异常类名不同：`ReadTimeout`）：

```
1) 正常下单：网关 → 订单服务 → 库存服务（HTTP 调用）
  下单前： 机械键盘 可售=10 已占用=0
  HTTP 201  耗时     66 ms  请求编号 14b5c4c9  订单 ORD-fa4f64d5 状态=CREATED
  下单后： 机械键盘 可售=8 已占用=2

2) 库存不足：库存服务明确拒绝，这是业务结果，返回 409
  当前： 显示器 可售=2 已占用=0
  HTTP 409  耗时     21 ms  请求编号 cbe3f362  库存不足

3) 一半成功一半失败：库存已经预留，但保存订单出错 → 订单服务调用「释放库存」做补偿
  下单前： 无线鼠标 可售=5 已占用=0
  HTTP 500  耗时     26 ms  请求编号 8f1b11ad  下单失败，已释放预留的库存：模拟：保存订单时数据库出错
  补偿后： 无线鼠标 可售=5 已占用=0 （库存回到了原样）

4) 库存服务变慢（每个请求慢 3 秒），订单服务只等 2 秒就放弃，返回 503
  下单前： 机械键盘 可售=8 已占用=2
  HTTP 503  耗时   2012 ms  请求编号 f448aba1  库存服务没有响应：SocketTimeoutException
  1.5 秒后： 机械键盘 可售=7 已占用=3
  注意「已占用」多了 1：库存服务其实在第 3 秒做完了预留，只是订单服务没等到。
  超时 ≠ 失败，超时 = 不知道。这种「占了库存却没有订单」的数据，要靠对账任务或预留超时自动释放来清理。

5) 库存服务随机出错（50% 返回 500，每次运行结果不同），订单服务把它当成「服务不可用」
  HTTP 201  耗时     35 ms  请求编号 2de4f8eb  订单 ORD-9486a46e 状态=CREATED
  HTTP 503  耗时     29 ms  请求编号 45d4d2b0  库存服务出错：HTTP 500
  ...
```

每一段都对应正文里的一个知识点：1 是服务间调用，2 是业务失败和技术故障要分开，3 是没有分布式事务时的补偿，4 是「超时等于不知道」，5 是部分失败。

## 手动试一试

```bash
# 所有请求都走网关
curl http://localhost:8080/api/inventory
curl -X POST http://localhost:8080/api/orders -H "Content-Type: application/json" \
     -d '{"userId":7,"productId":1,"quantity":1}'
curl http://localhost:8080/api/orders

# 看日志里的请求编号：同一个编号会出现在网关、订单服务、库存服务三处
docker compose --profile java logs -f

# 故障隔离：停掉库存服务
docker compose --profile java stop java-inventory
curl http://localhost:8080/api/orders           # 查订单照常可用（只读订单服务自己的库）
curl -X POST http://localhost:8080/api/orders -H "Content-Type: application/json" \
     -d '{"userId":7,"productId":1,"quantity":1}'   # 下单返回 503「库存服务没有响应」

# 独立部署：只重新发布库存服务，网关和订单服务不用动
docker compose --profile java up -d --build java-inventory

# 故障注入：让库存服务变慢 / 随机出错（直接调用库存服务的管理接口）
curl -X POST http://localhost:8082/admin/chaos -H "Content-Type: application/json" -d '{"delayMs":3000,"failRate":0}'
curl -X POST http://localhost:8082/admin/reset     # 恢复库存和开关

# 进数据库看看：订单库里没有库存表，库存库里没有订单表
docker compose exec order-db psql -U app -d order_db -c '\dt'
docker compose exec inventory-db psql -U app -d inventory_db -c '\dt'
```

## 不用 Docker 运行

先准备两个 PostgreSQL（或一个 PostgreSQL 里建两个库）：订单库 `localhost:5433/order_db`，库存库 `localhost:5434/inventory_db`，用户名密码都是 `app`。地址可以用环境变量 `DB_URL` 改。

```bash
# Java（JDK 17+，Maven 3.9），三个终端分别运行
cd java/inventory-service && mvn spring-boot:run
cd java/order-service     && mvn spring-boot:run
cd java/gateway           && mvn spring-boot:run

# Python（3.12），三个终端分别运行
cd python/inventory_service && pip install -r requirements.txt && uvicorn main:app --port 8082
cd python/order_service     && pip install -r requirements.txt && uvicorn main:app --port 8081
cd python/gateway           && pip install -r requirements.txt && uvicorn main:app --port 8080
```

## 目录结构

```
microservices/
├── docker-compose.yml        # 两个数据库 + Java 版三个服务（profile java）+ Python 版三个服务（profile python）
├── scripts/demo.py           # 一键体验脚本
├── java/                     # 三个互相独立的 Maven 项目（故意没有父工程：它们要能各自打包、各自发布）
│   ├── gateway/              # Spring Cloud Gateway：application.yml 里的路由 + RequestIdFilter.java
│   ├── order-service/        # OrderService.java（下单 + 补偿）、InventoryClient.java（远程调用 + 超时）
│   └── inventory-service/    # InventoryService.java（幂等预留、释放）、Chaos.java（故障注入）
└── python/                   # 三个互相独立的 FastAPI 程序，每个一个 main.py
    ├── gateway/
    ├── order_service/
    └── inventory_service/
```

## 这个范例故意没做的事（真实项目要补上）

| 缺的东西 | 真实项目用什么 | 本书哪里讲 |
| --- | --- | --- |
| 服务地址写死在环境变量里 | 注册中心 **Nacos** / Consul / Kubernetes Service | 4.8 |
| 订单服务手写 HTTP 调用 | **OpenFeign**（声明式 HTTP 客户端）、或 **gRPC** | 2.6 正文 |
| 只设了超时，没有熔断和重试 | **Sentinel** / **Resilience4j** | 5.5 |
| 补偿失败只打了日志 | 对账任务、**Seata**、Saga、本地消息表 | 5.4 |
| 日志靠请求编号手工串 | 链路追踪 **OpenTelemetry** / **SkyWalking** / Zipkin | 4.10 |
| 配置写在 yml 里 | 配置中心 **Nacos** / Apollo | 4.8 |
