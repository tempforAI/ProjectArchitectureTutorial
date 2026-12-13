# 入口层范例：Nginx + API 网关（Java / Python）

对应正文：[第 4 章 4.7 Nginx 与 API 网关](../../../chapters/04-tools/07-nginx-gateway.md)

这个范例搭了一个完整的「入口层」，请求从外到内依次经过：

```
curl / 浏览器
  → Nginx（:8000）            静态文件、在两个网关之间负载均衡、网关挂了自动换一个、按 IP 粗限流
    → API 网关集群             路由、鉴权（token → X-User-Id）、按用户限流、请求编号、实例间负载均衡
       ├─ Java 版：Spring Cloud Gateway（:8080）
       └─ Python 版：手写的简易网关（:8090）
      → 商品服务 × 2（product-1、product-2）    谁都能看
      → 订单服务 × 1（order-1）                 必须登录
  （Redis：两个网关共用的限流令牌桶）
```

为了演示，网关集群里的两个实例一个是 Java 写的、一个是 Python 写的，它们**功能完全一样**，连限流用的 Redis key 格式都一样，所以共用同一个令牌桶。真实项目里，这里会是同一个网关程序的多个副本。

| 功能 | Nginx（`nginx/nginx.conf`） | Java 网关 | Python 网关（`python/app/main.py`） |
| --- | --- | --- | --- |
| 静态文件 | `location /` | 不做 | 不做 |
| 在多个网关之间负载均衡、失败转移 | `upstream gateway_cluster` + `proxy_next_upstream` | 不做 | 不做 |
| 按 IP 粗限流（每秒 10 个） | `limit_req_zone` | 不做 | 不做 |
| 按路径路由、去掉 `/api` 前缀 | 不做 | `application.yml` 的 `routes` | `ROUTES` 和 `handle()` |
| 服务实例间负载均衡 + GET 失败重试 | 不做 | `lb://` + `Retry` 过滤器 | `Route.next_instance()` + 重试循环 |
| 鉴权：token → `X-User-Id` | 不做 | `AuthGatewayFilterFactory.java` | `handle()` 第 ③ 步 |
| 按用户限流（令牌桶，Redis） | 不做 | 内置 `RequestRateLimiter` + `RateLimitConfig.java` | `TOKEN_BUCKET_LUA` |
| 请求编号 `X-Request-Id`、访问日志 | 访问日志 | `RequestIdGlobalFilter.java` | `gateway()` 第 ① 步 |

后端服务（`backend/app.py`）只用 Python 写了一份，靠环境变量扮演不同服务、不同实例。它会在响应里返回 `served_by`（哪个实例处理的）和 `seen_headers`（收到了哪些关键请求头），方便你观察入口层做了什么。

## 一条命令启动

需要先安装 Docker。

```bash
docker compose up --build
```

第一次会下载镜像、编译 Java 项目，需要几分钟。启动后：

- Nginx（总入口）：http://localhost:8000 ，首页是 Nginx 直接返回的静态页面
- Java 网关：http://localhost:8080 ，路由列表：http://localhost:8080/actuator/gateway/routes
- Python 网关：http://localhost:8090

三个后端服务**没有**映射端口到你的电脑上：外面只能经过网关访问它们。这是网关鉴权能成立的前提，否则谁都可以绕过网关、伪造 `X-User-Id`。

## 一键体验

再开一个终端（只用 Python 标准库，不用装任何东西）：

```bash
python scripts/demo.py                          # 经过 Nginx
python scripts/demo.py http://localhost:8080    # 直接打 Java 网关
python scripts/demo.py http://localhost:8090    # 直接打 Python 网关
```

经过 Nginx 时的实际输出：

```
======== 1) 负载均衡：连续查 6 次商品，看是哪个网关、哪个商品实例处理的 ========
第 1 次：HTTP 200  网关=python-gateway         商品实例=product-1
第 2 次：HTTP 200  网关=spring-cloud-gateway   商品实例=product-2
第 3 次：HTTP 200  网关=python-gateway         商品实例=product-2
第 4 次：HTTP 200  网关=spring-cloud-gateway   商品实例=product-1
第 5 次：HTTP 200  网关=python-gateway         商品实例=product-1
第 6 次：HTTP 200  网关=spring-cloud-gateway   商品实例=product-2
网关分布：{'python-gateway': 3, 'spring-cloud-gateway': 3}    商品实例分布：{'product-1': 3, 'product-2': 3}

======== 2) 鉴权：不带 token 下单 → 网关直接拒绝，请求到不了订单服务 ========
HTTP 401：未登录或 token 无效，请在请求头带上 Authorization: Bearer <token>

======== 3) 带 token 下单，并且故意伪造 X-User-Id: 9999 ========
HTTP 200：订单属于用户 1001（伪造的 9999 被网关覆盖了）
订单服务实际收到的请求头：{'x-user-id': '1001', 'x-request-id': '6a3a38ce', 'x-forwarded-for': '172.17.0.1,172.17.0.5', 'x-real-ip': '172.17.0.1'}
注意：里面没有 authorization，原始 token 在网关就被拿掉了

======== 4) 限流：同一个用户 1 秒内连查 8 次订单（每秒补 2 个令牌，桶容量 4） ========
状态码： 200 200 200 200 429 429 429 429
成功 4 次，被限流 4 次
换一个用户不受影响： 200

======== 5) 没有匹配的路由 ========
HTTP 404
```

几点说明：

- 第 1 步：Nginx 在两个网关之间轮流分，网关又在两个商品实例之间轮流分，两层负载均衡叠在一起。
- 第 4 步：8 个请求有一半是 Java 网关处理的、一半是 Python 网关处理的，但限流结果和「只有一个网关」时一样，因为它们共用 Redis 里的同一个桶。偶尔你会看到成功 6 次：令牌桶的时间精确到秒（和 Spring 的实现一样），8 个请求恰好跨过了整秒，就多补了 2 个令牌。
- 第 3 步里 `x-forwarded-for` 有两个地址：第一个是你的电脑（Nginx 看到的客户端），第二个是 Nginx 自己（网关看到的上一跳）。

## 手动试一试

```bash
# 静态页面：Nginx 直接返回
curl http://localhost:8000/

# 看响应头：X-Gateway 是哪个网关，X-Upstream 是 Nginx 转给了哪个地址，X-Request-Id 是请求编号
curl -i http://localhost:8000/api/products/1

# 带 token 下单、查订单
curl -X POST http://localhost:8000/api/orders -H "Authorization: Bearer token-alice" \
     -H "Content-Type: application/json" -d '{"product_id": 2, "quantity": 1}'
curl http://localhost:8000/api/orders -H "Authorization: Bearer token-alice"

# 限流响应头（Java 网关的内置限流器会返回这几个头，Python 版也照着加了）
curl -i http://localhost:8080/api/orders -H "Authorization: Bearer token-bob" | grep -i ratelimit
# X-RateLimit-Remaining: 3
# X-RateLimit-Burst-Capacity: 4
# X-RateLimit-Replenish-Rate: 2

# Nginx 按 IP 限流：一下子发 40 个请求，大约 20 个成功、20 个 429
for i in $(seq 1 40); do curl -s -o /dev/null -w "%{http_code}\n" http://localhost:8000/api/products/3 & done | sort | uniq -c
```

### 实验：干掉一个实例，看入口层怎么兜底

```bash
# 1) 停掉一个商品实例：网关的 GET 重试会换到另一个实例，用户无感
docker compose stop product-2
for i in 1 2 3 4; do curl -s http://localhost:8000/api/products/1; echo; done    # 全部由 product-1 返回

# 2) 停掉 Java 网关：Nginx 连不上它，自动换到 Python 网关
docker compose stop java-gateway
for i in 1 2 3 4; do curl -s -o /dev/null -D - http://localhost:8000/api/products/1 | grep -i x-gateway; done
# 全部是 python-gateway

# 3) 恢复
docker compose start product-2 java-gateway
```

如果一个服务的**所有**实例都挂了：Python 网关返回 503，Spring Cloud Gateway 默认返回 500（连接异常没有被单独处理）。生产环境一般会再加熔断降级，返回一个友好的提示，第 5 章会讲。

## 不用 Docker 运行

先启动一个 Redis（端口 6379），然后开 5 个终端：

```bash
# 三个后端实例（需要 pip install -r backend/requirements.txt）
cd backend
SERVICE_NAME=product-service INSTANCE_ID=product-1 PORT=9001 python app.py
SERVICE_NAME=product-service INSTANCE_ID=product-2 PORT=9002 python app.py
SERVICE_NAME=order-service   INSTANCE_ID=order-1   PORT=9101 python app.py

# Java 网关（JDK 17+，Maven 3.9），默认就连 localhost:9001 / 9002 / 9101
cd java && mvn spring-boot:run

# Python 网关（3.10+）
cd python && pip install -r requirements.txt && uvicorn app.main:app --port 8090
```

这时没有 Nginx，直接用 `python scripts/demo.py http://localhost:8080` 或 `:8090` 体验网关部分。

## 目录结构

```
gateway/
├── docker-compose.yml          # Nginx + 两个网关 + 三个后端实例 + Redis
├── scripts/demo.py             # 一键体验脚本
├── nginx/
│   ├── nginx.conf              # 反向代理、负载均衡、限流、超时，每行都有注释
│   └── html/index.html         # Nginx 直接返回的静态首页
├── backend/app.py              # 模拟的商品服务 / 订单服务（同一份代码，环境变量决定身份）
├── java/                       # Spring Cloud Gateway（Spring Boot 3.5 + Spring Cloud 2025.0）
│   ├── pom.xml
│   └── src/main/
│       ├── resources/application.yml           # 路由、负载均衡、限流、超时全在这里
│       └── java/com/example/gateway/
│           ├── AuthGatewayFilterFactory.java   # 自定义鉴权过滤器
│           ├── RequestIdGlobalFilter.java      # 全局过滤器：请求编号 + 访问日志
│           ├── RateLimitConfig.java            # 限流按什么来限（用户 / IP）
│           └── DemoTokens.java                 # 演示用的 token 表
└── python/app/main.py          # 手写的简易网关：一个文件看懂网关在做什么
```
