# 4.10 可观测性：Prometheus、Grafana、ELK

> 📺 配套视频：[videos/ch04-10-observability.mp4](../../videos/ch04-10-observability.mp4) ｜ 💻 代码：[code/04-tools/observability](../../code/04-tools/observability/)

学完这一节，你应该能回答：

1. 「可观测性」到底是什么？和「监控」有什么区别？
2. 指标、日志、链路这三大支柱，各自回答什么问题？为什么缺一不可？
3. Prometheus 是怎么采集指标的？Counter、Gauge、Histogram 怎么选？为什么要看 P99 而不是平均值？
4. 日志为什么要结构化？ELK 和 Loki 有什么不同？
5. 链路追踪是怎么把一次请求在多个服务里的经过串起来的？OpenTelemetry、Jaeger、SkyWalking 是什么关系？
6. **出了事故，怎么用三件套一步步定位问题？不同阶段的团队该上哪些工具？**

---

## 4.10.1 一句话认识：后厨的「大屏、录像和流转单」

你的餐厅生意越来越好，一天几千单。某天晚上，好几桌客人投诉「菜上得太慢」。店长想搞清楚怎么回事，他手上有三样东西：

**一、后厨墙上的大屏。** 实时显示：这一小时出了多少单、平均出餐时间、最慢的 1% 订单用了多久、退单率是多少。大屏一看就知道：出餐时间从平时的 15 分钟涨到了 40 分钟，退单率也上去了。**大屏告诉你「出事了」，但说不清为什么。**

**二、每张订单上贴的流转单。** 每张订单从下单开始，经过切配、炒制、装盘、传菜，每一站都盖个章，写上时间。店长随手拿起一张慢的订单一看：切配 2 分钟、炒制 3 分钟、**传菜等了 30 分钟**。原来问题出在传菜。**流转单告诉你「慢在哪一步」。**

**三、后厨的监控录像和值班日志本。** 店长按流转单上的时间去翻录像：原来传菜员今晚请假了一个，剩下一个人跑不过来，日志本上也记着「19:20 传菜员小王请假」。**录像和日志告诉你「具体发生了什么」。**

更妙的是：每张订单都有一个**单号**，大屏上的异常、流转单、录像里的那一刻，都能用单号对上。

| 餐厅 | 回答什么问题 | 软件里叫 | 常用工具 |
| --- | --- | --- | --- |
| **后厨大屏** | 整体怎么样？有没有出事？ | **指标**（Metrics） | Prometheus + Grafana |
| **订单流转单** | 一次请求经过了哪些环节，慢在哪一步？ | **链路追踪**（Tracing） | OpenTelemetry + Jaeger / SkyWalking |
| **监控录像、值班日志** | 那一刻具体发生了什么？ | **日志**（Logging） | ELK、Loki |
| **订单单号** | 把三样东西串起来 | **traceId** | 三者共用 |

**可观测性**（Observability）就是：**不用登录服务器、不用改代码加打印，只看系统对外输出的指标、日志、链路，就能回答「系统现在怎么样、哪里出了问题、为什么」。**

---

## 4.10.2 没有可观测性的时候：用户比你先知道

电商平台大促当晚，下单接口出了问题。没有可观测性时，事情是这样发展的：

1. **21:03**，用户在社交媒体上吐槽「下单一直转圈」；
2. **21:15**，客服接到大量投诉，在群里问「是不是系统出问题了」；
3. **21:20**，开发登录服务器，`tail -f` 看日志，几台服务器的日志刷得飞快，看不出头绪；
4. **21:40**，有人猜是数据库慢，DBA 查了说数据库正常；
5. **22:10**，在某一台服务器的日志里翻到支付接口超时的报错，终于找到方向；
6. **22:30**，联系支付服务的团队，对方说「我们这边看着正常啊」……

问题在哪？

| 问题 | 原因 |
| --- | --- |
| 用户比你先知道 | 没有指标和告警，出了问题没人通知 |
| 不知道影响多大 | 不知道错误率是 1% 还是 50%，不知道是所有接口还是一个接口 |
| 日志找不到 | 日志散落在几十台服务器上，格式五花八门，只能一台台 grep |
| 不知道慢在哪 | 一次下单经过网关、订单、库存、支付四个服务，不知道是哪个服务、哪一步慢 |
| 互相甩锅 | 每个团队都说「我这边正常」，因为没有一条贯穿全程的证据 |

有了可观测性，同样的事故会变成：**21:01** 告警「下单错误率 28%，P99 耗时 1 秒」→ 打开看板，发现只有下单接口异常 → 点进一条慢请求的链路，看到时间都花在「扣款」这一步 → 用 traceId 搜日志，看到支付接口返回「余额服务超时」→ **21:10** 找到原因。

---

## 4.10.3 三大支柱：各管一段，缺一不可

| | 指标 Metrics | 日志 Logging | 链路 Tracing |
| --- | --- | --- | --- |
| **是什么** | 一组随时间变化的数字 | 一条条带时间的事件记录 | 一次请求经过的所有环节和耗时 |
| **回答** | 系统**整体**怎么样？ | 某一刻**具体**发生了什么？ | 一次请求**慢在哪**、**错在哪**？ |
| **例子** | 下单 QPS 230、错误率 0.5%、P99 180 毫秒 | `order failed: payment declined, user=u39` | 下单 872ms = 查库存 21ms + 扣款 841ms |
| **数据量** | 小，和请求量无关 | 大，和请求量成正比 | 大，通常要采样 |
| **适合** | 看趋势、做告警、画看板 | 查具体错误、审计 | 定位跨服务的性能瓶颈 |
| **不适合** | 查某一个用户的问题 | 看整体趋势（要聚合，慢且贵） | 看整体情况（只是采样） |

三者的典型配合方式，就是一个**从面到点**的过程：

```mermaid
flowchart LR
    A[指标告警<br/>下单错误率 28%] --> B[看板<br/>只有下单接口异常<br/>P99 涨到 1 秒]
    B --> C[链路<br/>找一条慢请求<br/>时间都花在扣款]
    C --> D[日志<br/>用 traceId 搜<br/>支付返回余额服务超时]
    D --> E[定位原因]
```

### 监控和可观测性有什么区别

- **监控**：你提前想好「可能会出什么问题」，然后盯着它们。比如 CPU 超过 80% 就报警。它回答的是**已知的问题**。
- **可观测性**：系统输出了足够丰富的数据，**出了你没想到的问题，也能顺藤摸瓜查出来**。

举个例子：「华东区的安卓用户，用优惠券下单时特别慢」。监控大盘上不会有这样一个面板，但如果你的链路和日志里带上了地区、客户端、是否用券这些信息，你就能把这些请求筛出来分析。

监控是可观测性的一部分，可观测性是监控的升级版。

---

## 4.10.4 指标：Prometheus + Grafana

### Prometheus 怎么采集：「拉」

Prometheus 是目前最主流的开源指标系统，最初由 SoundCloud 开发，现在是 CNCF（云原生计算基金会）的毕业项目，和 Kubernetes 同一个级别。

它的工作方式很简单：**每个服务暴露一个 HTTP 接口，Prometheus 每隔 15 秒来拉一次（scrape）**，把拿到的数字存进自己的时序数据库。

```mermaid
flowchart LR
    J[order-java<br/>/actuator/prometheus] -- 每 15 秒拉一次 --> P[(Prometheus<br/>时序数据库)]
    Y[order-python<br/>/metrics] -- 每 15 秒拉一次 --> P
    P -- PromQL 查询 --> G[Grafana<br/>看板]
    P -- 告警规则 --> AM[Alertmanager<br/>去重、分组、通知]
    AM --> IM[钉钉 / 飞书 / 短信]
```

服务的指标接口返回的是纯文本，打开浏览器就能看：

```
orders_placed_total{application="order-java",result="success"} 1014.0
orders_placed_total{application="order-java",result="failed"} 50.0
orders_inflight{application="order-java"} 3.0
http_server_requests_seconds_bucket{application="order-java",uri="/api/orders",le="0.1"} 980
http_server_requests_seconds_bucket{application="order-java",uri="/api/orders",le="0.25"} 1060
```

每一行是：**指标名 + 一组标签 + 当前值**。指标名加上一组具体的标签值，就是一条**时间序列**。

为什么是「拉」而不是服务主动「推」？拉模式下，Prometheus 掌握主动权：服务挂了，拉不到数据，`up` 指标立刻变成 0，这本身就是一个告警信号；服务也不用关心 Prometheus 在哪。对于跑完就结束的批处理任务，Prometheus 提供了 Pushgateway 作为补充。

### 四种指标类型

| 类型 | 特点 | 例子 | 怎么用 |
| --- | --- | --- | --- |
| **Counter 计数器** | 只增不减，重启归零 | 下单总次数、错误总次数 | 用 `rate()` 算出每秒增长多少 |
| **Gauge 仪表** | 可增可减，表示「当前值」 | 处理中的订单数、内存使用量、队列长度 | 直接看值 |
| **Histogram 直方图** | 把观测值按区间（桶）计数 | 请求耗时 | 用 `histogram_quantile()` 算 P95、P99 |
| **Summary 摘要** | 在客户端算好分位数 | 请求耗时 | 多个实例的分位数**不能合并**，一般优先用 Histogram |

选择的口诀：**累计次数用 Counter，当前状态用 Gauge，耗时和大小用 Histogram。**

### 为什么要看 P99，而不是平均值

假设 100 个请求，99 个用了 50 毫秒，1 个用了 5 秒：

- **平均值** = (99 × 50 + 5000) ÷ 100 ≈ **100 毫秒**，看起来很健康；
- **P99** = 99% 的请求都比它快 = **约 5 秒**，说明有 1% 的用户等了 5 秒。

如果你的网站每天 100 万次请求，1% 就是 1 万个等了 5 秒的用户。平均值把他们「平均」掉了。这就是为什么看板上要同时看 **P50（中位数，大多数人的体验）、P95、P99（长尾用户的体验）**。

Prometheus 算 P99 靠的是直方图：把耗时分到一个个桶里（≤10ms 的有多少、≤25ms 的有多少……），再估算 99% 落在哪个位置。所以 Java 版要在配置里**打开直方图**，否则只有平均值和最大值。

### PromQL：三个最常用的写法

```promql
# 1. 每秒请求数（QPS）：rate 算的是 Counter 在最近 1 分钟里平均每秒增长多少
sum by (application) (rate(http_server_requests_seconds_count{uri="/api/orders"}[1m]))

# 2. 错误率：5xx 的 QPS ÷ 总 QPS
sum(rate(http_server_requests_seconds_count{uri="/api/orders", outcome="SERVER_ERROR"}[1m]))
  /
sum(rate(http_server_requests_seconds_count{uri="/api/orders"}[1m]))

# 3. P99 耗时：先把所有实例的桶加起来，再算分位数
histogram_quantile(0.99, sum by (le) (rate(http_server_requests_seconds_bucket{uri="/api/orders"}[1m])))
```

### 看什么：RED 和 USE

指标可以有成千上万个，到底看哪些？业界有两套简单的方法：

| 方法 | 适用对象 | 三个指标 |
| --- | --- | --- |
| **RED** | 服务、接口 | **R**ate 请求速率、**E**rrors 错误率、**D**uration 耗时 |
| **USE** | 资源（CPU、内存、磁盘、连接池） | **U**tilization 使用率、**S**aturation 饱和度（排队了多少）、**E**rrors 错误数 |

Google SRE 提出的**四个黄金信号**（延迟、流量、错误、饱和度）和它们是一个意思。范例的 Grafana 看板就是按 RED 组织的：第一行是 QPS、错误率、P99，第二、三行是按服务拆开的趋势图。

### 标签的坑：基数爆炸

标签让指标可以按维度拆分，但**每一种标签值的组合都是一条独立的时间序列**。如果你把用户 id 放进标签：

```
orders_placed_total{user_id="u1"} ...
orders_placed_total{user_id="u2"} ...
...一百万个用户，一百万条时间序列
```

Prometheus 的内存会被迅速撑爆。这叫**高基数**（High Cardinality）问题。规则是：**标签的取值必须是有限的、可枚举的**（服务名、接口、状态码、结果），用户 id、订单号、完整 URL 这类东西放到日志和链路里去。

范例的 Python 中间件特意用路由模板（`/api/orders/{id}`）而不是真实路径（`/api/orders/123`）做标签，就是这个原因。Spring Boot 默认也是这样做的。

### Grafana 和告警

**Grafana** 负责把 Prometheus 里的数字画成图，它本身不存数据，可以同时接 Prometheus、Elasticsearch、Loki、Jaeger、MySQL 等几十种数据源。范例通过 provisioning（预配置）在启动时自动添加数据源和看板，打开就能用。

**告警**规则写在 Prometheus 里，条件持续成立一段时间（`for`）才触发，避免网络抖一下就把人吵醒：

```yaml
- alert: OrderHighErrorRate
  expr: |
    sum by (application) (rate(http_server_requests_seconds_count{uri="/api/orders", outcome="SERVER_ERROR"}[1m]))
      / sum by (application) (rate(http_server_requests_seconds_count{uri="/api/orders"}[1m]))
      > 0.05
  for: 1m
```

触发后交给 **Alertmanager**，它负责去重（同一个问题不要发一百条）、分组（同一个服务的多条告警合成一条）、静默（维护期间不发）、路由（数据库的告警发给 DBA）。

好的告警有一个原则：**告警应该是「需要人立刻处理」的事情。** 「CPU 超过 80%」不一定需要处理，「下单错误率超过 5%」一定需要。告警太多，大家就会习惯性忽略，等真正的事故来了也没人看。所以优先对 **用户能感受到的症状**（错误率、耗时）告警，而不是对原因（CPU、内存）告警。

---

## 4.10.5 日志：结构化、集中化

### 第一步：结构化

传统日志长这样：

```
2026-12-13 14:30:24 ERROR OrderService - order failed: payment declined, sku=1002 qty=2 user=u39
```

人看着挺好，但日志系统要按「用户」「级别」搜索时，就得写正则去切分，格式稍有变化就切错。**结构化日志**直接输出 JSON，每个字段都有名字：

```json
{"@timestamp":"2026-12-13T14:30:24.519Z","log":{"level":"ERROR","logger":"com.example.obs.OrderService"},
 "service":{"name":"order-java"},"message":"order failed: payment declined, sku=1002 qty=2 user=u39",
 "traceId":"30119eeb2995490e693478a9a7b01703","spanId":"483d6427547066f4"}
```

Spring Boot 3.4 起内置了结构化日志，一行配置就行：

```yaml
logging:
  structured:
    format:
      console: ecs     # ECS 是 Elastic 定义的通用字段规范，也可以选 logstash、gelf
```

注意日志里自动带上了 **traceId**：这是 Micrometer Tracing 把当前请求的 traceId 放进了日志上下文（MDC）。有了它，日志和链路就能对上。

### 日志该打什么，不该打什么

| 该打 | 不该打 |
| --- | --- |
| 关键业务事件：下单成功、支付失败、退款 | 密码、token、完整的银行卡号、身份证号 |
| 错误和异常，带上下文（谁、做什么、参数） | 每个请求的完整请求体和响应体（量太大，还可能有隐私数据） |
| 外部调用失败、重试、降级 | 循环里的调试日志 |
| 带上 traceId、用户 id、订单号这些可检索的字段 | 「进入方法」「退出方法」这种没有信息量的日志 |

**日志级别**也要用对：`ERROR` 表示需要人处理的错误；`WARN` 表示异常但系统能自己处理（比如重试成功、参数不合法）；`INFO` 记录关键业务事件；`DEBUG` 平时关闭。生产环境打满 `DEBUG` 日志，磁盘和日志系统的成本会非常高。

### 第二步：集中化，ELK 还是 Loki

几十个服务、几百个容器，日志必须集中到一个地方才能搜。容器里的日志输出到标准输出，由节点上的采集器统一收集：

```mermaid
flowchart LR
    C1[容器 stdout] --> A[采集器<br/>Filebeat / Fluent Bit / Alloy]
    C2[容器 stdout] --> A
    A --> ES[(Elasticsearch<br/>全文索引)]
    A --> LK[(Loki<br/>只索引标签)]
    ES --> KB[Kibana]
    LK --> GF[Grafana]
```

| | **ELK**（Elasticsearch + Logstash + Kibana） | **Loki**（Grafana Labs 出品） |
| --- | --- | --- |
| 存储方式 | 对日志内容做**全文索引** | **只索引标签**（服务名、级别），内容压缩存储 |
| 搜索能力 | 很强，任意关键词毫秒级搜索、复杂聚合分析 | 先按标签筛选，再在结果里逐行匹配，大范围搜索较慢 |
| 成本 | 高，索引往往比原始日志还大，吃内存和磁盘 | 低，存储可以放对象存储 |
| 运维 | 较重，Elasticsearch 集群调优是门手艺 | 轻 |
| 适合 | 要对日志做复杂查询分析、安全审计 | 已经在用 Grafana，主要按服务、traceId 查日志 |

ELK 的「L」现在常被更轻量的 **Filebeat** 或 **Fluent Bit** 替代（有时叫 EFK），Logstash 只在需要复杂加工时使用。Elasticsearch 本身在 4.5 节讲过，它既能做搜索也能存日志。

---

## 4.10.6 链路追踪：一次请求的「流转单」

### trace 和 span

一次下单请求，从网关进来，经过订单服务，订单服务又调了库存服务和支付服务。**链路追踪**把这一路的每一个环节记录下来：

- **trace**：一次完整的请求，有一个全局唯一的 **traceId**；
- **span**：其中的一个环节（一次 HTTP 调用、一次数据库查询、一段业务逻辑），记录开始时间、耗时、所属服务、父 span 是谁。

画出来就是一张瀑布图（范例在 Jaeger 里看到的真实数据）：

```
order-java   POST /api/orders      ████████████████████████████████████  872 ms
order-java     inventory.check     █                                       21 ms
order-java     payment.charge       ███████████████████████████████████  841 ms  ← 慢在这里
```

一眼就能看出时间花在了扣款上。

### 跨服务怎么串起来：上下文传播

订单服务调用支付服务时，怎么让支付服务知道「我属于同一个 trace」？答案是**把 traceId 放在请求头里传过去**。W3C 制定了标准的请求头格式：

```
traceparent: 00-30119eeb2995490e693478a9a7b01703-483d6427547066f4-01
             版本  traceId（32 位）                   父 spanId（16 位）  是否采样
```

下游服务收到请求，从头里读出 traceId，自己新建的 span 都挂在这个 trace 下面。这件事由框架自动完成：Spring 的 `RestClient`、`WebClient`，Python 的 httpx 加上 OpenTelemetry 的埋点库，发请求时都会自动带上这个头。消息队列也一样，traceId 放在消息头里传递。

### 采样：不是每个请求都要记

链路数据量和请求量成正比，每秒一万次请求，每个请求十几个 span，存储压力很大。所以生产环境通常要**采样**：

- **头部采样**：请求一进来就决定记不记，比如只记 10%。简单，但可能恰好漏掉出错的那次；
- **尾部采样**：先全部收集，请求结束后再决定，比如「出错的和慢的全部保留，正常的只留 1%」。效果好，但需要一个中间层（OpenTelemetry Collector）暂存数据。

范例为了演示设成了 100% 采样（`management.tracing.sampling.probability: 1.0`）。

### OpenTelemetry、Jaeger、SkyWalking 是什么关系

这几个名字常常一起出现，容易混：

| 名字 | 是什么 | 类比 |
| --- | --- | --- |
| **OpenTelemetry**（OTel） | **标准 + SDK**：定义了指标、日志、链路的数据格式和传输协议（OTLP），提供各语言的埋点库 | 统一的「流转单格式」和「盖章工具」 |
| **Jaeger** | 链路数据的**存储和查询界面**，原生支持 OTLP | 存放流转单的档案室 |
| **Zipkin** | 和 Jaeger 类似，更早出现 | 另一个档案室 |
| **Grafana Tempo** | Grafana 家的链路存储，存储成本低，和 Grafana、Loki 打通 | 同上 |
| **SkyWalking** | 国产开源的 **APM 全家桶**：自带 Java Agent（不改代码就能埋点）、存储、界面、拓扑图、告警 | 一整套「从盖章到档案室」的一体化方案 |

**OpenTelemetry 是目前的事实标准**：你的代码只依赖 OTel 的接口，后端想用 Jaeger、Tempo 还是云厂商的服务，改一下配置就行，不用改代码。范例的 Java 版通过 Micrometer Tracing 桥接到 OTel，Python 版直接用 OTel SDK，都用 OTLP 协议发给 Jaeger。

**SkyWalking** 在国内 Java 团队里非常流行，最大的优点是**无侵入**：启动时加一个 `-javaagent` 参数，Spring MVC、Dubbo、MyBatis、Redis、Kafka 的调用全部自动记录，还能画出服务之间的调用拓扑图。OpenTelemetry 也提供了类似的 Java Agent。

---

## 4.10.7 完整例子：订单服务的「一次事故排查」

### 第 0 步：需求

电商平台的订单服务（Java）和推荐团队写的服务（Python）要在大促前补齐可观测性。要求：

1. 有一个看板，能看到下单的 QPS、错误率、P50/P95/P99 耗时，以及成功、失败的订单数；
2. 错误率超过 5%、P99 超过 500 毫秒、服务挂掉时，自动告警；
3. 能看到一次下单在「查库存」「扣款」各花了多少时间；
4. 日志集中、结构化，并且能用一个 id 把日志和链路对上；
5. Java 和 Python 的指标名、日志字段统一，一个看板同时看两个服务。

### 第 1 步：选型

| 需求 | 选择 | 理由 |
| --- | --- | --- |
| 指标采集和存储 | **Prometheus** | 事实标准，Spring Boot 和 Python 都有现成的库 |
| 看板 | **Grafana** | 能同时接 Prometheus、Jaeger、Loki，一个界面看全部 |
| 告警 | **Prometheus 告警规则 + Alertmanager** | 和指标在一起，规则即代码 |
| 埋点标准 | **OpenTelemetry**（Java 通过 Micrometer Tracing 桥接） | 不绑定后端 |
| 链路存储 | **Jaeger** | 开源、轻量，原生支持 OTLP；演示用单机版 |
| 日志 | **结构化 JSON 输出到标准输出**，生产环境用 Loki 或 ELK 收集 | 本地演示先用 `docker compose logs` |

### 第 2 步：Java 版，指标

Spring Boot 加上 `spring-boot-starter-actuator` 和 `micrometer-registry-prometheus` 两个依赖，**HTTP 请求的次数和耗时、JVM 内存、GC、线程池、数据库连接池的指标全部自动有了**，访问 `/actuator/prometheus` 就能看到。

要算 P99，还需要在配置里打开直方图，并给所有指标加一个 `application` 标签：

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  metrics:
    tags:
      application: ${spring.application.name}
    distribution:
      percentiles-histogram:
        http.server.requests: true
```

业务指标要自己埋。用 Micrometer 的 `Counter` 和 `Gauge`：

```java
// 计数器：Prometheus 里叫 orders_placed_total，用 rate() 算出每秒下单量
this.success = Counter.builder("orders.placed").tag("result", "success").register(meters);
this.failed  = Counter.builder("orders.placed").tag("result", "failed").register(meters);
// Gauge：正在处理中的订单数，堆积了说明下游变慢了
meters.gauge("orders.inflight", inflight);
```

> **一个真实踩到的坑**：最开始指标名叫 `orders.created`，结果 Prometheus 里出现的是 `orders_total`。原因是 `_created` 在 OpenMetrics 格式里是保留后缀（表示计数器的创建时间），被吃掉了。改名为 `orders.placed` 解决。

### 第 3 步：Java 版，链路和日志

再加两个依赖：`micrometer-tracing-bridge-otel`（生成 traceId，用 OpenTelemetry 实现）和 `opentelemetry-exporter-otlp`（把 span 发出去）。HTTP 请求的 span 会自动生成。业务里的步骤用 Micrometer 的 **Observation** API 埋点，**一次埋点同时得到一个耗时指标和一个 span**：

```java
// 一次调用，同时得到指标 inventory_check_seconds 和链路里的 inventory.check 这一段
Observation.createNotStarted("inventory.check", observations)
        .lowCardinalityKeyValue("sku", sku)
        .observe(() -> sleep(20, 40));

boolean paid = Observation.createNotStarted("payment.charge", observations)
        .observe(() -> {
            sleep(30, 60);
            return ThreadLocalRandom.current().nextDouble() >= chaos.errorRate();
        });

if (!paid) {
    failed.increment();
    log.error("order failed: payment declined, sku={} qty={} user={}", sku, qty, userId);
    throw new OrderException(502, "payment_failed");
}
```

注意 `lowCardinalityKeyValue`：名字已经在提醒你，这个值会变成指标的标签，**必须是低基数的**。商品只有几种可以放；如果是用户 id，就要用 `highCardinalityKeyValue`，它只进链路，不进指标。

链路发到哪里由配置决定，范例在 docker compose 里通过环境变量 `MANAGEMENT_OTLP_TRACING_ENDPOINT=http://jaeger:4318/v1/traces` 打开。日志用前面讲的 `logging.structured.format.console: ecs`，traceId 会自动出现在每一行日志里。

接口返回里也带上 traceId，用户反馈问题时，客服拿着这个 id 就能查到完整的日志和链路：

```java
body.put("trace_id", tracer.currentSpan().context().traceId());
```

### 第 4 步：Python 版

Python 版用 `prometheus-client` 定义指标，**名字和标签特意和 Java 版对齐**，这样 Grafana 里一条查询同时覆盖两个服务：

```python
HTTP_REQUESTS = Histogram(
    "http_server_requests_seconds", "HTTP 请求耗时",
    ["application", "method", "uri", "status", "outcome"], buckets=BUCKETS)
ORDERS = Counter("orders_placed", "创建订单的次数", ["application", "result"])   # 自动加 _total
INFLIGHT = Gauge("orders_inflight", "正在处理中的订单数", ["application"])

@app.middleware("http")
async def record_http_metrics(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    route = request.scope.get("route")
    uri = route.path if route else "UNKNOWN"     # 用路由模板，不用真实路径，防止基数爆炸
    HTTP_REQUESTS.labels(APP, request.method, uri, str(response.status_code),
                         outcome_of(response.status_code)).observe(time.perf_counter() - start)
    return response
```

链路用 OpenTelemetry SDK，`FastAPIInstrumentor` 自动为每个 HTTP 请求创建 span，业务步骤手动加：

```python
with tracer.start_as_current_span("payment.charge"), PAYMENT_CHARGE.labels(APP).time():
    await asyncio.sleep(random.uniform(0.030, 0.060) + chaos["slow_ms"] / 1000)
    paid = random.random() >= chaos["error_rate"]
```

一个 `with` 同时开了一个 span 和一个计时器，效果和 Java 的 Observation 一样。日志用一个自定义的 `JsonFormatter`，字段名（`@timestamp`、`log.level`、`message`、`traceId`）和 Java 版的 ECS 格式一致，在 ELK 或 Loki 里用同一套查询语句就能查两种语言的日志。

### 第 5 步：Prometheus、告警、Grafana

`prometheus/prometheus.yml` 告诉 Prometheus 去哪里拉指标：

```yaml
scrape_configs:
  - job_name: order-java
    metrics_path: /actuator/prometheus
    static_configs:
      - targets: ["order-java:8080"]
  - job_name: order-python
    metrics_path: /metrics
    static_configs:
      - targets: ["order-python:8090"]
```

在 Kubernetes 里不会这样写死地址，而是用服务发现自动找到所有 Pod（`kubernetes_sd_configs`，或者 Prometheus Operator 的 `ServiceMonitor`）。

`prometheus/alerts.yml` 里有三条告警：错误率超过 5%、P99 超过 500 毫秒、服务拉不到指标。Grafana 的看板 `order-service.json` 有 10 个面板，按 RED 组织，最上面一排是四个大数字：QPS、错误率、P99、处理中的订单数。

### 第 6 步：跑起来，制造一次事故

```bash
cd code/04-tools/observability
docker compose up -d --build
python scripts/load.py --seconds 100 --chaos 0.3 800    # 30% 扣款失败，扣款额外慢 800 毫秒
```

`load.py` 先通过 `/admin/chaos` 接口注入故障，然后对两个服务各开 4 个并发压 100 秒，最后直接向 Prometheus 查询。实测输出：

```
客户端统计（服务, 状态码）→ 次数
  http://localhost:8080        200  302
  http://localhost:8080        502  126
  http://localhost:8090        200  301
  http://localhost:8090        502  127
  http://localhost:8080 的一个失败请求 trace_id = 30119eeb2995490e693478a9a7b01703

Prometheus 查询结果（最近 1 分钟）
  错误率    order-java     0.272
  错误率    order-python   0.292
  P99 秒  order-java     0.974
  P99 秒  order-python   0.997

当前告警
  OrderSlowP99  order-java  firing
  OrderHighErrorRate  order-python  firing
  OrderHighErrorRate  order-java  firing
  OrderSlowP99  order-python  firing
```

现在按「从面到点」的顺序排查：

1. **指标说「出事了」**：告警触发，看板上错误率从 0 跳到约 28%，P99 从 0.17 秒涨到接近 1 秒。「处理中的订单」也明显变多了，说明请求在堆积；
2. **看板缩小范围**：「各步骤平均耗时」面板上，`payment_charge` 那条线从 45 毫秒涨到了 850 毫秒左右，`inventory_check` 没变。问题在扣款；
3. **链路确认**：在 Jaeger 里搜 `30119eeb...`，瀑布图上 `payment.charge` 占了 841 毫秒，整个请求 872 毫秒；
4. **日志给出细节**：`docker compose logs order-java | grep 30119eeb...`，看到 `order failed: payment declined, sku=1002 qty=2 user=u39`。

在真实系统里，第 4 步通常会看到支付服务返回的具体错误，比如「余额服务连接池耗尽」，这就找到根因了。整个过程不需要登录任何一台服务器。

---

## 4.10.8 同类工具怎么选

### 一张大表

| 工具 | 管什么 | 优点 | 代价 | 适合 |
| --- | --- | --- | --- | --- |
| **Prometheus** | 指标 | 事实标准，生态最好，PromQL 强大 | 单机存储，长期保存和高可用要另配 | **几乎所有团队的指标首选** |
| **VictoriaMetrics / Thanos** | 指标（长期存储、集群） | 兼容 Prometheus，存储省、能水平扩展 | 多一套组件 | Prometheus 规模不够时 |
| **Grafana** | 看板 | 能接几十种数据源，社区看板多 | 看板多了要管理 | **几乎所有团队** |
| **ELK / EFK** | 日志 | 全文检索、聚合分析能力最强 | 资源消耗大，Elasticsearch 运维有门槛 | 日志查询分析需求复杂、要做审计 |
| **Loki** | 日志 | 成本低，和 Grafana 一体 | 大范围全文搜索慢 | 已用 Grafana，按服务和 traceId 查日志为主 |
| **OpenTelemetry** | 埋点标准和 SDK（指标、日志、链路） | 厂商中立，一次埋点到处可用 | 部分语言的日志、指标支持还在完善 | **新项目埋点首选** |
| **Jaeger** | 链路存储和查询 | 开源、轻量、原生 OTLP | 只管链路 | 想要独立的开源链路系统 |
| **Grafana Tempo** | 链路存储 | 存储便宜，和 Grafana、Loki 联动 | 查询主要靠 traceId | Grafana 全家桶用户 |
| **SkyWalking** | APM 一体化（链路、指标、拓扑、告警） | Java Agent 无侵入，拓扑图好用，中文社区活跃 | 非 Java 语言的支持弱一些 | **国内 Java 微服务团队** |
| **云厂商 APM / 可观测平台**（阿里云 ARMS、腾讯云 APM、Datadog、New Relic） | 全部 | 开箱即用，不用运维 | 按量付费，规模大了很贵 | 不想自己搭、预算充足 |

### 怎么选

```mermaid
flowchart TD
    A[要补可观测性] --> B{团队有人维护这些组件吗？}
    B -- 没有 --> C[云厂商的可观测平台<br/>ARMS / Datadog 等]
    B -- 有 --> D[指标：Prometheus + Grafana<br/>先把 RED 看板和告警做起来]
    D --> E{日志怎么存？}
    E -- 主要按服务、traceId 查<br/>想省钱 --> F[Loki]
    E -- 要复杂检索、审计分析 --> G[ELK / EFK]
    D --> H{链路怎么做？}
    H -- 以 Java 为主<br/>想不改代码 --> I[SkyWalking]
    H -- 多语言<br/>想要标准、不绑定 --> J[OpenTelemetry<br/>+ Jaeger 或 Tempo]
```

一句话版本：

- **指标**：Prometheus + Grafana，没什么悬念。
- **日志**：先结构化；存储想省钱用 Loki，要强检索用 ELK。
- **链路**：埋点用 OpenTelemetry；Java 为主、想无侵入，SkyWalking 也很好。
- **没人运维**：直接用云厂商的服务，把精力放在业务上。

---

## 4.10.9 什么时候该引入什么

可观测性不是「要不要」的问题，而是「做到什么程度」的问题。对照第 6 章的演进主线：

| 阶段 | 系统状态 | 该做到什么程度 |
| --- | --- | --- |
| **小面馆**：单体，一两台服务器 | 一个应用 + 一个数据库 | 日志写到文件并按天切割；用云厂商自带的主机监控看 CPU、内存；加一个简单的健康检查和可用性探测（拨测）。**就够了** |
| **大餐厅**：拆了几个服务 | 3 到 10 个服务，开始出现「到底是哪个服务慢」的问题 | **Prometheus + Grafana** 做 RED 看板和告警；日志结构化，集中到 **Loki** 或 ELK；日志里带上 traceId |
| **连锁店**：几十个微服务，大促弹性扩容 | 一次请求经过五六个服务 | 加上**链路追踪**（OpenTelemetry + Jaeger/Tempo，或 SkyWalking）；尾部采样；告警分级和值班制度；考虑 SLO（服务等级目标） |

### 先别急着上的情况

| 情况 | 为什么 | 怎么办 |
| --- | --- | --- |
| **单体应用就要上全套** | Prometheus、Grafana、ELK、Jaeger 加起来比你的应用还重 | 先用云厂商的基础监控 + 结构化日志 |
| **ELK 撑不住了还硬撑** | Elasticsearch 集群吃掉了一半的服务器预算 | 换 Loki，或者减少日志量（去掉无用日志、降低级别） |
| **链路 100% 采样上生产** | 存储费用失控 | 头部采样 1% 到 10%，或者尾部采样只留错误和慢请求 |
| **看板做了几十个，没人看** | 看板不是越多越好 | 每个服务一个 RED 看板，加一个全局总览就够了 |

---

## 4.10.10 常见误区和坑

| 坑 | 表现 | 怎么避免 |
| --- | --- | --- |
| **只看平均值** | 平均耗时 100 毫秒很健康，用户却在投诉卡顿 | 看 P95、P99；Java 要打开 `percentiles-histogram` |
| **标签放了用户 id、订单号** | Prometheus 内存暴涨甚至崩溃 | 标签只放有限的枚举值；高基数的信息放日志和链路 |
| **告警太多** | 一天几百条告警，大家都设成了免打扰，真事故没人看到 | 只对需要人立刻处理的症状告警；`for` 设置持续时间；Alertmanager 分组去重 |
| **只对原因告警** | CPU 90% 告警了，但用户其实没受影响；数据库慢了，却没告警 | 优先对用户能感受到的症状（错误率、耗时）告警 |
| **日志不结构化** | 每次查日志都要写正则；不同服务格式不一样 | 统一 JSON 格式和字段名 |
| **日志里打了密码、手机号** | 合规风险；日志系统的权限通常比数据库松 | 敏感字段脱敏或者干脆不打 |
| **日志、链路对不上** | 看到一条慢链路，却找不到对应的日志 | 日志里带 traceId；接口返回里也带上 |
| **跨服务链路断了** | 每个服务各有一段链路，串不起来 | 用框架提供的 HTTP 客户端（会自动传 `traceparent` 头）；消息队列也要传 |
| **`for` 设得太短或没设** | 一次抖动就告警 | 一般 1 到 5 分钟 |
| **监控系统和业务一起挂** | 机房出问题时，监控也看不到了 | 监控系统独立部署；加上外部拨测 |
| **只有技术指标，没有业务指标** | 系统一切正常，但订单量掉了一半没人发现 | 埋下单量、支付成功率这类业务指标，并对异常下跌告警 |

---

## 4.10.11 检查清单

**指标**

- [ ] 每个服务都暴露了指标接口，Prometheus 的 Targets 页面全部是 `up`
- [ ] 有按 RED 组织的看板：QPS、错误率、P50/P95/P99 耗时
- [ ] 耗时用 Histogram，能算分位数
- [ ] 标签都是低基数的枚举值，没有用户 id、订单号、完整 URL
- [ ] 有关键业务指标：下单量、支付成功率等
- [ ] 告警针对用户能感受到的症状，设置了持续时间，有明确的接收人

**日志**

- [ ] 输出结构化 JSON 到标准输出，各服务字段名统一
- [ ] 每行日志带 traceId
- [ ] 级别用对了，生产环境没有开 DEBUG
- [ ] 没有密码、token、完整证件号等敏感信息
- [ ] 日志集中收集，能按服务、级别、traceId 检索

**链路**

- [ ] HTTP、数据库、缓存、消息队列的调用都有 span
- [ ] 跨服务调用的 traceId 能传下去，链路是完整的
- [ ] 设置了合理的采样策略
- [ ] 接口返回或错误页面里带 traceId，方便用户反馈时定位

---

## 动手练习

**练习 1（理解）**：下面这些需求，分别用指标、日志、链路中的哪一个最合适？

1. 过去一周，每天几点是下单高峰？
2. 用户 u39 说他昨晚 8 点的订单付款失败了，为什么？
3. 下单接口 P99 突然从 200 毫秒涨到 2 秒，是哪个下游服务慢了？
4. 支付成功率低于 95% 时通知值班人员。

<details>
<summary>参考答案</summary>

1. **指标**：`rate(orders_placed_total[1h])` 画一周的趋势图。这是看整体趋势，指标最合适，又快又省。
2. **日志**：按用户 id 和时间范围搜日志，找到那次失败的记录；如果日志里有 traceId，再去链路里看完整过程。
3. **链路**：找几条慢请求的链路，看瀑布图里哪个 span 变长了。指标能告诉你「变慢了」，但说不清是哪个下游。
4. **指标 + 告警**：用 PromQL 算成功率，写成告警规则。

</details>

**练习 2（计算）**：一个接口 1 分钟内收到 1000 个请求，其中 950 个在 50 毫秒内完成，40 个用了 200 毫秒，10 个用了 3 秒。它的平均耗时、P95、P99 大约是多少？哪个数字最能反映「有用户在卡顿」？

<details>
<summary>参考答案</summary>

- **平均值** = (950 × 50 + 40 × 200 + 10 × 3000) ÷ 1000 = (47500 + 8000 + 30000) ÷ 1000 ≈ **85.5 毫秒**；
- **P95**：第 950 个请求还在 50 毫秒以内，第 951 到 990 个是 200 毫秒，所以 P95 ≈ **50 毫秒**（刚好在边界上，Prometheus 用桶估算时会在 50 到 200 之间插值）；
- **P99**：第 990 个请求是 200 毫秒，第 991 到 1000 个是 3 秒，P99 ≈ **200 毫秒**，P99.9 则是 **3 秒**。

平均值 85 毫秒看起来很健康，但有 1% 的用户等了 3 秒。最能反映问题的是 **P99.9**（或者直接看「超过 1 秒的请求占比」）。这也说明分位数要看多个，流量大的核心接口还要关注 P99.9。

</details>

**练习 3（排错）**：小李给订单服务加了一个指标，上线后 Prometheus 的内存从 2GB 涨到了 30GB。他的代码是这样的，问题在哪？怎么改？

```java
Counter.builder("orders.placed")
       .tag("user_id", userId)
       .tag("order_id", orderId)
       .register(meters)
       .increment();
```

<details>
<summary>参考答案</summary>

`user_id` 和 `order_id` 是**高基数**标签：每个用户、每个订单都会产生一条新的时间序列，几百万个订单就是几百万条时间序列，Prometheus 的内存被撑爆了。

改法：

- 指标里去掉这两个标签，只保留有限的维度，比如 `result`（成功、失败）、`channel`（App、小程序、网页）；
- 用户 id 和订单号写进**日志**（`log.info("order created, order_id={} user={}", ...)`）和**链路**（用 Observation 的 `highCardinalityKeyValue`，它只进链路不进指标）；
- 想知道「某个用户下了多少单」，这是业务查询，应该查数据库，不是监控系统的职责。

</details>

**练习 4（动手）**：用范例代码完成一次「告警演练」：

1. `docker compose up -d --build` 启动全部组件，打开 Grafana 看板；
2. 运行 `python scripts/load.py --seconds 120 --chaos 0 1500`（不失败，但每次扣款慢 1.5 秒）；
3. 观察：看板上哪些面板变了？哪条告警会触发？错误率告警会触发吗？
4. 在 Jaeger 里找一条请求，确认慢在哪一步；
5. 思考：如果你只有错误率告警，这次事故能被发现吗？

<details>
<summary>参考答案</summary>

3. P99 耗时、各步骤平均耗时（`payment_charge` 那条线）、处理中的订单数会明显上升；QPS 会下降（每个请求变慢了，同样的并发下每秒完成的请求变少）。`OrderSlowP99` 会在条件持续 1 分钟后变成 firing；**错误率告警不会触发**，因为请求最终都成功了。
4. Jaeger 里 `payment.charge` 这个 span 大约 1.5 秒。
5. 不能。「变慢」和「出错」是两类不同的问题，用户同样会感受到。所以告警至少要覆盖 RED 里的 E（错误）和 D（耗时）两项。很多严重事故的表现正是「没有报错，只是很慢」，比如连接池耗尽时请求都在排队。

</details>

**练习 5（思考）**：你们团队有 5 个 Java 微服务和 2 个 Go 服务，跑在云上的 Kubernetes 里，目前只有云厂商自带的 CPU、内存监控。老板给了你两周时间「把可观测性建起来」。你会按什么顺序做？

<details>
<summary>参考答案</summary>

按「投入产出比」从高到低：

1. **第一周前半：指标和告警**。部署 Prometheus + Grafana（可以用 Helm 装 kube-prometheus-stack，自带 Kubernetes 的各种看板）；Java 服务加 Actuator + Micrometer，Go 服务加 Prometheus 客户端；每个服务一个 RED 看板；配上错误率、P99、服务存活三条告警，接到值班群。这一步完成后，「用户比你先知道」的问题就解决了；
2. **第一周后半：日志**。所有服务输出结构化 JSON，统一字段名；部署 Loki（成本低、和 Grafana 一体），用采集器收集容器日志；
3. **第二周：链路**。Java 服务可以先用 OpenTelemetry Java Agent（或 SkyWalking Agent）无侵入接入；Go 服务用 OTel SDK；后端用 Jaeger 或 Tempo；日志里带上 traceId，打通「指标 → 链路 → 日志」；
4. **之后持续做**：补业务指标、调整告警阈值、写事故复盘、逐步引入 SLO。

如果团队人手实在紧张，也可以直接评估云厂商的可观测平台，用钱换时间。

</details>

---

**上一节**：[4.9 Docker 与 Kubernetes：从「能跑」到「能扩」](./09-docker-kubernetes.md) ｜ **下一节**：[4.11 工具选型总表](./11-tool-selection.md)
