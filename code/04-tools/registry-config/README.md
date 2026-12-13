# 注册中心与配置中心范例：Consul（Java / Python）

对应正文：[第 4 章 4.8 注册中心与配置中心：Nacos、Consul](../../../chapters/04-tools/08-nacos-consul.md)

一个「库存服务」`inventory-service`，Java 和 Python 各跑两个实例，**全部注册到 Consul 的同一个服务名下**。演示三件事：

| 演示 | 怎么看 | Java 代码 | Python 代码 |
| --- | --- | --- | --- |
| 服务注册：启动时登记，关闭时注销 | Consul 网页的 Services 页面 | 引入 `spring-cloud-starter-consul-discovery` + `application.yml` 的 `discovery` 段，零代码 | `consul_client.py` 的 `register()` / `deregister()`，在 `main.py` 的 `lifespan` 里调用 |
| 服务发现 + 负载均衡：用服务名调用，不写 IP | `GET /discovery/inventory-service`、`GET /call/stock/{sku}` | `DiscoveryClient`、`@LoadBalanced RestClient`（`AppConfig.java`） | `healthy_instances()` + 轮询 |
| 健康检查：不健康的实例自动被摘掉 | `POST /admin/health?status=down` | `HealthSwitch.java`（一个可手动弄坏的 `HealthIndicator`） | `/health` 接口 + `healthy` 变量 |
| 配置中心：改配置不用重启 | 在 Consul 的 Key/Value 页面改 `config/inventory-service/data` | `spring-cloud-starter-consul-config` + `InventoryProperties.java` | `watch_config()`：阻塞查询监听变化 |

Python 版没有用第三方 Consul 客户端库，而是直接调 Consul 的 HTTP API（一共 4 个接口），让你看清「注册、发现、读配置」底层到底在做什么。

## 一条命令启动

```bash
docker compose up --build
```

启动后：

- Consul 控制台：http://localhost:8500/ui （Services 页能看到 4 个实例和它们的健康状态）
- Java 实例：http://localhost:8081 、http://localhost:8082
- Python 实例：http://localhost:8091 、http://localhost:8092

## 一键体验

```bash
python scripts/demo.py                          # 从 Java 实例 1 发起
python scripts/demo.py http://localhost:8091    # 从 Python 实例 1 发起
```

实际输出（本机测试时的端口不同，内容一样）：

```
从实例 inventory-java-18551 发起

======== 1) 服务发现：问注册中心，inventory-service 现在有哪些健康实例 ========
  inventory-java-18551     172.17.0.1:18551       语言=java
  inventory-java-18552     172.17.0.1:18552       语言=java
  inventory-python-18561   172.17.0.1:18561       语言=python
  inventory-python-18562   172.17.0.1:18562       语言=python

======== 2) 用服务名调用 8 次：负载均衡在所有健康实例之间轮流分 ========
   {'inventory-python-18561': 2, 'inventory-python-18562': 2, 'inventory-java-18551': 2, 'inventory-java-18552': 2}

======== 3) 健康检查：把 inventory-java-18551 弄成不健康，等 Consul 体检发现它 ========
  0.6 秒后，inventory-java-18551 从健康列表里消失了（Consul 每 5 秒体检一次）
   再调用 8 次： {'inventory-python-18562': 3, 'inventory-java-18552': 3, 'inventory-python-18561': 2}
  恢复健康后 2.2 秒，它又回到了列表里

======== 4) 配置中心：在 Consul 里打开秒杀开关，不重启任何服务 ========
  修改前： {'sku': 'sku-2', 'stock': 8, 'low_stock': True, 'flash_sale': False, 'banner': '日常价', ...}
  1.7 秒后生效： {'sku': 'sku-2', 'stock': 8, 'low_stock': False, 'flash_sale': True, 'banner': '双十一秒杀，全场五折', ...}
  其他实例也都拿到了新配置：
    inventory-python-18561   banner=双十一秒杀，全场五折
    inventory-python-18562   banner=双十一秒杀，全场五折
    inventory-java-18551     banner=双十一秒杀，全场五折
    inventory-java-18552     banner=双十一秒杀，全场五折
```

几点观察：

- 第 3 步「多少秒后消失」取决于 Consul 下一次体检什么时候到，在 0 到 5 秒之间。
- 第 4 步 Java 版大约 1 到 2 秒生效（Spring Cloud Consul 每秒检查一次）；Python 版用的是 Consul 的**阻塞查询**，配置一变请求立刻返回，通常 0.1 秒内就生效。
- Java 和 Python 实例混在一起被发现、被调用，调用方完全不关心对方是什么语言。注册中心只认「服务名 + 地址 + 端口 + 健康状态」。

## 手动试一试

```bash
# 1. 用服务名调用（多执行几次，看 instance 字段在变）
curl http://localhost:8081/call/stock/sku-1

# 2. 直接问 Consul：有哪些健康实例
curl "http://localhost:8500/v1/health/service/inventory-service?passing=true"

# 3. 优雅下线：停掉一个实例，它会主动注销，Consul 里立刻少一个
docker compose stop python-inventory-2

# 4. 硬崩溃：直接杀掉一个实例，它来不及注销，只能等 Consul 体检发现（最多约 5 秒变红，30 秒后被注销）
docker compose kill java-inventory-2

# 5. 改配置：网页上改，或者用命令行
docker compose exec consul consul kv put config/inventory-service/data \
  'inventory:
  low-stock-threshold: 100
  flash-sale-enabled: true
  banner: "限时秒杀"'
curl http://localhost:8091/config      # 几秒内就变了
```

## 不用 Docker 运行

先启动一个 Consul：

```bash
docker run -d --name consul -p 8500:8500 hashicorp/consul:1.20 agent -dev -client 0.0.0.0
docker cp consul/inventory-service.yml consul:/tmp/inv.yml
docker exec consul consul kv put config/inventory-service/data @/tmp/inv.yml
```

然后启动实例。注意 `SERVICE_HOST` 要填一个 **Consul 容器能访问到的地址**（它要来做健康检查），Linux 上一般是 `172.17.0.1`，Mac / Windows 的 Docker Desktop 用 `host.docker.internal`：

```bash
# Java（JDK 17+，Maven 3.9）
cd java && mvn -q package -DskipTests
SERVER_PORT=8081 SERVICE_HOST=172.17.0.1 java -jar target/registry-config-demo-1.0.0.jar
SERVER_PORT=8082 SERVICE_HOST=172.17.0.1 java -jar target/registry-config-demo-1.0.0.jar

# Python（3.10+）
cd python && pip install -r requirements.txt
PORT=8091 SERVICE_HOST=172.17.0.1 uvicorn app.main:app --host 0.0.0.0 --port 8091
PORT=8092 SERVICE_HOST=172.17.0.1 uvicorn app.main:app --host 0.0.0.0 --port 8092
```

## 想换成 Nacos？

正文 4.8.7 节有 Nacos 版本的依赖和配置写法。业务代码（`InventoryController`、`InventoryProperties`）一行都不用改，只换依赖和 `application.yml`，这正是 Spring Cloud 「抽象层」的价值。

## 目录结构

```
registry-config/
├── docker-compose.yml               # Consul + 写入配置的一次性任务 + 4 个库存服务实例
├── consul/inventory-service.yml     # 写进 Consul KV 的远程配置
├── scripts/demo.py                  # 一键体验脚本
├── java/                            # Spring Boot 3.5 + Spring Cloud Consul
│   └── src/main/
│       ├── resources/application.yml           # 注册、健康检查、配置中心的全部配置
│       └── java/com/example/registry/
│           ├── InventoryController.java        # 查库存、发现、用服务名调用
│           ├── InventoryProperties.java        # 会被动态刷新的配置对象
│           ├── HealthSwitch.java               # 可手动弄坏的健康检查项
│           └── AppConfig.java                  # @LoadBalanced RestClient
└── python/app/
    ├── consul_client.py             # 直接调 Consul HTTP API：注册、注销、发现、读 KV
    └── main.py                      # 和 Java 版对等的接口 + 配置监听后台任务
```
