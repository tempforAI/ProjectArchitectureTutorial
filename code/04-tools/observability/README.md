# 可观测性范例：指标、日志、链路三件套（Java / Python）

对应正文：[第 4 章 4.10 可观测性：Prometheus、Grafana、ELK](../../../chapters/04-tools/10-observability.md)

一个「订单服务」，Java 和 Python 各一份，接口、指标名、日志字段都对齐。下单流程是「查库存 → 扣款」，可以注入故障（让扣款按比例失败、变慢），然后用三件套把问题找出来：

| 支柱 | 回答的问题 | Java 怎么做 | Python 怎么做 | 去哪里看 |
| --- | --- | --- | --- | --- |
| **指标** Metrics | 系统整体怎么样？QPS、错误率、P99 | Micrometer + Actuator，`/actuator/prometheus` | `prometheus-client`，`/metrics` | Prometheus 拉取 → Grafana 看板、告警 |
| **日志** Logging | 这一次具体发生了什么？ | Spring Boot 结构化日志（ECS JSON），自动带 `traceId` | 自定义 `JsonFormatter`，字段和 Java 一致 | `docker compose logs`（生产环境进 ELK 或 Loki） |
| **链路** Tracing | 这一次慢在哪一步？ | Micrometer Tracing + OpenTelemetry，`Observation` 埋点 | OpenTelemetry SDK + FastAPI 自动埋点 | Jaeger 网页 |

三者靠 **traceId** 串起来：接口返回里、每一行日志里、Jaeger 里都是同一个 id。

## 目录

```
observability/
├── java/                       Spring Boot 3.5
│   └── src/main/java/com/example/obs/
│       ├── OrderService.java     计数器、Gauge、Observation（一次埋点同时得到指标和 span）
│       ├── OrderController.java  返回 trace_id；/admin/chaos 故障注入
│       └── Chaos.java
│   └── src/main/resources/application.yml   直方图、采样率、结构化日志
├── python/                     FastAPI
│   └── app/
│       ├── main.py               指标定义、HTTP 耗时中间件、下单流程
│       └── telemetry.py          OpenTelemetry 初始化、JSON 日志
├── prometheus/
│   ├── prometheus.yml            拉哪些服务
│   └── alerts.yml                错误率、P99、服务挂了 三条告警
├── grafana/
│   ├── provisioning/             启动时自动配置数据源（Prometheus、Jaeger）和看板
│   └── dashboards/order-service.json   一个 10 个面板的看板
├── docker-compose.yml          两个服务 + Prometheus + Grafana + Jaeger
└── scripts/load.py             制造流量 + 注入故障 + 向 Prometheus 查询验证（只用标准库）
```

## 一条命令启动

```bash
docker compose up -d --build
```

| 地址 | 说明 |
| --- | --- |
| http://localhost:3000 | Grafana，账号 `admin` / `admin`，看板在「架构教程 → 订单服务：指标总览」 |
| http://localhost:9090 | Prometheus，Status → Targets 看拉取状态，Alerts 看告警 |
| http://localhost:16686 | Jaeger，按服务或 traceId 查链路 |
| http://localhost:8080/actuator/prometheus | Java 版的原始指标 |
| http://localhost:8090/metrics | Python 版的原始指标 |

宿主机端口冲突时可以改：`GRAFANA_PORT=13000 PROMETHEUS_PORT=19090 docker compose up -d`。

## 接口

```bash
# 下单（返回里带 trace_id）
curl -X POST localhost:8080/api/orders -H 'Content-Type: application/json' -d '{"sku":"1001","qty":2,"userId":"u42"}'
# {"order_id":"0e018917","qty":2,"amount":598,"lang":"java","sku":"1001","trace_id":"a3721cb4f7cd2da5e2c5a0892c28461b"}

# 注入故障：30% 的扣款失败，每次扣款额外慢 800 毫秒
curl -X POST 'localhost:8080/admin/chaos?errorRate=0.3&slowMs=800'
# 恢复
curl -X POST 'localhost:8080/admin/chaos?errorRate=0&slowMs=0'
```

Python 版（8090 端口）完全一样。

## 实验一：正常流量

```bash
python scripts/load.py --seconds 40
```

实际输出（测试时用的是 185xx 端口，内容一样）：

```
客户端统计（服务, 状态码）→ 次数
  http://localhost:8080        200  1014
  http://localhost:8080        404  50
  http://localhost:8090        200  1041
  http://localhost:8090        404  70

Prometheus 查询结果（最近 1 分钟）
  QPS    order-java     23.301
  P99 秒  order-java     0.170
  ...
```

404 是故意发的不存在的商品，属于客户端错误（`outcome="CLIENT_ERROR"`），不算进错误率。

## 实验二：制造一次事故，看三件套怎么配合

```bash
python scripts/load.py --seconds 100 --chaos 0.3 800
```

实际输出：

```
客户端统计（服务, 状态码）→ 次数
  http://localhost:8080        200  302
  http://localhost:8080        404  18
  http://localhost:8080        502  126
  http://localhost:8090        200  301
  http://localhost:8090        404  21
  http://localhost:8090        502  127
  http://localhost:8080 的一个失败请求 trace_id = 30119eeb2995490e693478a9a7b01703（拿去 Jaeger 搜索，或在日志里 grep）
  http://localhost:8090 的一个失败请求 trace_id = 7b56d36aba4d89f1e94cb7f824dca0c0（拿去 Jaeger 搜索，或在日志里 grep）

Prometheus 查询结果（最近 1 分钟）
  QPS    order-java     ...
  错误率    order-java     0.272
  错误率    order-python   0.292
  P99 秒  order-java     0.974
  P99 秒  order-python   0.997

当前告警（pending 表示条件成立但还没持续够 for 的时间，firing 表示已经触发）
  OrderSlowP99  order-java  firing
  OrderHighErrorRate  order-python  firing
  OrderHighErrorRate  order-java  firing
  OrderSlowP99  order-python  firing
```

排查的顺序正好是三件套的分工：

**第 1 步，指标告诉你「出事了」**：Grafana 看板上错误率从 0 跳到约 28%，P99 从 0.17 秒涨到接近 1 秒，Prometheus 的两条告警变成 firing。

**第 2 步，链路告诉你「慢在哪」**：在 Jaeger 里搜索上面那个 trace_id，能看到这次请求的时间花在哪一步：

```
order-java   http post /api/orders   872 ms
order-java   inventory.check          21 ms   sku=1002
order-java   payment.charge          841 ms   ← 慢在扣款
```

Python 版：

```
order-python POST /api/orders   890 ms
order-python inventory.check     41 ms
order-python payment.charge     847 ms
```

**第 3 步，日志告诉你「具体发生了什么」**：用同一个 trace_id 搜日志：

```bash
docker compose logs order-java | grep 30119eeb2995490e693478a9a7b01703
```

```json
{"@timestamp":"2026-12-13T14:30:24.519708836Z","log":{"level":"ERROR","logger":"com.example.obs.OrderService"},
 "service":{"name":"order-java"},"message":"order failed: payment declined, sku=1002 qty=2 user=u39",
 "traceId":"30119eeb2995490e693478a9a7b01703","spanId":"483d6427547066f4", ...}
```

Python 版的日志字段名和 Java 一样：

```json
{"@timestamp": "2026-12-13T14:30:25.482139+00:00", "log": {"level": "ERROR", "logger": "order"},
 "service": {"name": "order-python"}, "message": "order failed: payment declined, sku=1002 qty=1 user=u191",
 "traceId": "7b56d36aba4d89f1e94cb7f824dca0c0", "spanId": "2d77bf031442de80"}
```

实验结束记得恢复：`python scripts/load.py --seconds 10`（会把两个服务的故障注入都设回 0）。

## 测试记录

本仓库的测试环境里，Java 和 Python 服务直接跑在本机，Prometheus、Grafana、Jaeger 跑在容器里（Prometheus 通过 `host.docker.internal` 拉取本机服务的指标）。验证结果：

- Prometheus 的 3 个拉取目标都是 `up`；Python 服务停掉时 `OrderServiceDown` 告警会触发；
- 注入故障后 `OrderHighErrorRate`、`OrderSlowP99` 在两个服务上都变成 `firing`；
- Grafana 自动加载了 Prometheus、Jaeger 两个数据源和看板，看板上 10 个面板的 14 条查询全部有数据；
- Jaeger 里能查到两个服务的链路，每次下单有 3 个 span（HTTP 请求、查库存、扣款）；
- 日志里的 `traceId` 和接口返回的 `trace_id`、Jaeger 里的 id 一致。

## 几个容易踩的坑（代码里都有注释）

- **计数器名字别以 `created` 结尾**：在 OpenMetrics 格式里 `_created` 是保留后缀，Micrometer 会把 `orders.created` 变成 `orders_total`。范例里用的是 `orders.placed`。
- **`management.otlp.tracing.endpoint` 不能写成空字符串**：空字符串会被当成非法地址，应用启动失败。要么不写，要么写完整地址。
- **标签里不要放订单号、用户 id**：每个不同的值都是一条新的时间序列，Prometheus 很快会被撑爆。Python 版的中间件特意用路由模板 `/api/orders/{id}` 而不是真实路径当标签。
- **只有开了直方图才能算 P99**：Java 版在 `application.yml` 里打开了 `percentiles-histogram`，Python 版用 `Histogram` 而不是 `Summary`。
- **Python 的 uvicorn 默认只监听 127.0.0.1**：Prometheus 在容器里访问不到，要加 `--host 0.0.0.0`（Dockerfile 里已经加了）。

## 清理

```bash
docker compose down
```
