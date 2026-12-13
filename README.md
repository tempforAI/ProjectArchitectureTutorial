# 程序设计与架构：从零讲明白「什么时候选什么」

这是一套写给**刚入行的后端同学**、甚至**几乎没有编程基础的人**也能读懂的架构教程。

市面上很多架构资料只告诉你「微服务是什么」「Kafka 怎么用」，却很少讲清楚：

- **我现在这个项目，到底该用哪种架构？**
- **这个工具什么时候该引入，什么时候根本没必要？**
- **两个看起来差不多的方案，该怎么取舍？**

这套教程的每一个知识点，都会回答同样的三个问题：

| 问题 | 你会得到什么 |
| --- | --- |
| 1. 它解决什么问题？ | 先用一个生活里的比喻，再用一个真实的业务场景，讲清楚「痛点」在哪里 |
| 2. 它的优点和代价是什么？ | 一张对比表：性能、复杂度、团队成本、运维成本 |
| 3. 什么时候选，什么时候别选？ | 「该引入 / 该升级 / 该拆分」的信号清单，以及一棵决策树 |

每一章都配有：

- **图文讲解**：先讲比喻，再讲原理，最后讲取舍
- **可运行的代码**：Java（Spring Boot 3）和 Python（FastAPI）各一份，用 `docker compose` 一条命令跑起来
- **配音动画视频**：3 到 7 分钟的动画讲解（架构图逐步搭建、请求和数据流动、代码逐行讲解、对比表和决策树），中文配音加字幕

---

## 全书目录

> 全部 6 章 42 节都已完成。每一节都有：图文正文、Java 和 Python 两份可运行代码、一个配音动画视频（带字幕）。
> 视频总时长约 3 小时，每段 3 到 7 分钟。

### 第 1 章　架构选型方法论 ✅

[阅读正文](chapters/01-methodology/README.md) ｜ [代码](code/01-methodology/) ｜ [视频](videos/ch01-methodology.mp4)（6 分 42 秒）

1.1 架构到底是什么：那些「改起来很贵」的决定  
1.2 没有最好的架构，只有最合适的架构  
1.3 质量属性：性能、可用性、可扩展性、可维护性、安全、成本  
1.4 影响选择的三个现实：业务阶段、团队规模、流量与预算  
1.5 两层决策：宏观架构怎么选，模块内部怎么选  
1.6 完整实例：给「社区团购小程序」做一次架构选型  
1.7 架构决策记录（ADR）怎么写  
1.8 常见的选型误区  
1.9 选型检查清单与练习  

### 第 2 章　宏观架构：系统整体该长什么样 ✅

[本章导读](chapters/02-macro/README.md)

| 小节 | 正文 | 代码 | 视频 |
| --- | --- | --- | --- |
| 2.1 | [单体架构：小饭馆的厨房](chapters/02-macro/01-monolith.md) | [代码](code/02-macro/monolith/) | [视频](videos/ch02-01-monolith.mp4)（4 分 03 秒） |
| 2.2 | [分层架构：前台、后厨、仓库各管一摊](chapters/02-macro/02-layered.md) | [代码](code/02-macro/layered/) | [视频](videos/ch02-02-layered.mp4)（4 分 21 秒） |
| 2.3 | [模块化单体：一个厨房里分出独立的灶台](chapters/02-macro/03-modular-monolith.md) | [代码](code/02-macro/modular-monolith/) | [视频](videos/ch02-03-modular-monolith.mp4)（4 分 17 秒） |
| 2.4 | [六边形架构 / 整洁架构：让业务核心不依赖任何工具](chapters/02-macro/04-hexagonal-clean.md) | [代码](code/02-macro/hexagonal/) | [视频](videos/ch02-04-hexagonal-clean.mp4)（4 分 24 秒） |
| 2.5 | [SOA 与 ESB：大企业的「总调度台」](chapters/02-macro/05-soa-esb.md) | [代码](code/02-macro/soa-esb/) | [视频](videos/ch02-05-soa-esb.mp4)（4 分 25 秒） |
| 2.6 | [微服务：连锁餐厅的分工协作](chapters/02-macro/06-microservices.md) | [代码](code/02-macro/microservices/) | [视频](videos/ch02-06-microservices.mp4)（4 分 24 秒） |
| 2.7 | [事件驱动架构：用「叫号」代替「站着等」](chapters/02-macro/07-event-driven.md) | [代码](code/02-macro/event-driven/) | [视频](videos/ch02-07-event-driven.mp4)（4 分 25 秒） |
| 2.8 | [CQRS 与事件溯源：点菜和看账分开处理](chapters/02-macro/08-cqrs-event-sourcing.md) | [代码](code/02-macro/cqrs-es/) | [视频](videos/ch02-08-cqrs-event-sourcing.mp4)（4 分 44 秒） |
| 2.9 | [Serverless：用多少付多少的「共享厨房」](chapters/02-macro/09-serverless.md) | [代码](code/02-macro/serverless/) | [视频](videos/ch02-09-serverless.mp4)（3 分 57 秒） |
| 2.10 | [演进路线：什么信号出现时，才值得从单体走向微服务](chapters/02-macro/10-evolution.md) | [代码](code/02-macro/evolution-signals/) | [视频](videos/ch02-10-evolution.mp4)（4 分 59 秒） |
| 2.11 | [宏观架构决策树](chapters/02-macro/11-decision-tree.md) | [代码](code/02-macro/decision-tree/) | [视频](videos/ch02-11-decision-tree.mp4)（4 分 05 秒） |

### 第 3 章　模块级设计：一个模块内部怎么组织 ✅

[本章导读](chapters/03-module/README.md)

| 小节 | 正文 | 代码 | 视频 |
| --- | --- | --- | --- |
| 3.1 | [什么是好代码：高内聚、低耦合](chapters/03-module/01-cohesion-coupling.md) | [代码](code/03-module/cohesion-coupling/) | [视频](videos/ch03-01-cohesion-coupling.mp4)（4 分 09 秒） |
| 3.2 | [SOLID 五原则：把「好代码」变成五条可以检查的规则](chapters/03-module/02-solid.md) | [代码](code/03-module/solid/) | [视频](videos/ch03-02-solid.mp4)（3 分 57 秒） |
| 3.3 | [八个高频设计模式：全部用电商场景讲](chapters/03-module/03-design-patterns.md) | [代码](code/03-module/design-patterns/) | [视频](videos/ch03-03-design-patterns.mp4)（5 分 02 秒） |
| 3.4 | [什么时候用模式，什么时候 if-else 就够了](chapters/03-module/04-when-to-use-patterns.md) | [代码](code/03-module/when-patterns/) | [视频](videos/ch03-04-when-to-use-patterns.mp4)（3 分 20 秒） |
| 3.5 | [DDD 战术设计：用一个订单聚合讲透](chapters/03-module/05-ddd-tactical.md) | [代码](code/03-module/ddd-tactical/) | [视频](videos/ch03-05-ddd-tactical.mp4)（3 分 44 秒） |
| 3.6 | [模块内部的分层：每一层放什么](chapters/03-module/06-module-layers.md) | [代码](code/03-module/module-layers/) | [视频](videos/ch03-06-module-layers.mp4)（4 分 13 秒） |
| 3.7 | [模块级决策树：拿到问题，先问什么](chapters/03-module/07-decision-tree.md) | [代码](code/03-module/decision-tree/) | [视频](videos/ch03-07-decision-tree.mp4)（3 分 42 秒） |

### 第 4 章　常用中间件与工具：何时引入，怎么选 ✅

[本章导读](chapters/04-tools/README.md)

| 小节 | 正文 | 代码 | 视频 |
| --- | --- | --- | --- |
| 4.1 | [Redis：缓存、计数器、分布式锁、排行榜](chapters/04-tools/01-redis.md) | [代码](code/04-tools/redis/) | [视频](videos/ch04-01-redis.mp4)（6 分 24 秒） |
| 4.2 | [Kafka：高吞吐的事件流平台](chapters/04-tools/02-kafka.md) | [代码](code/04-tools/kafka/) | [视频](videos/ch04-02-kafka.mp4)（4 分 00 秒） |
| 4.3 | [RabbitMQ 与 RocketMQ：Kafka 之外的消息队列怎么选](chapters/04-tools/03-rabbitmq-rocketmq.md) | [代码](code/04-tools/rabbitmq/) | [视频](videos/ch04-03-rabbitmq-rocketmq.mp4)（3 分 49 秒） |
| 4.4 | [MySQL 与 PostgreSQL：关系型数据库的选择](chapters/04-tools/04-mysql-postgresql.md) | [代码](code/04-tools/rdbms/) | [视频](videos/ch04-04-mysql-postgresql.mp4)（3 分 34 秒） |
| 4.5 | [Elasticsearch：搜索与日志分析](chapters/04-tools/05-elasticsearch.md) | [代码](code/04-tools/elasticsearch/) | [视频](videos/ch04-05-elasticsearch.mp4)（3 分 17 秒） |
| 4.6 | [MongoDB：什么时候值得用文档数据库](chapters/04-tools/06-mongodb.md) | [代码](code/04-tools/mongodb/) | [视频](videos/ch04-06-mongodb.mp4)（3 分 25 秒） |
| 4.7 | [Nginx 与 API 网关（Spring Cloud Gateway / Kong）](chapters/04-tools/07-nginx-gateway.md) | [代码](code/04-tools/gateway/) | [视频](videos/ch04-07-nginx-gateway.mp4)（5 分 05 秒） |
| 4.8 | [注册中心与配置中心：Nacos、Consul](chapters/04-tools/08-nacos-consul.md) | [代码](code/04-tools/registry-config/) | [视频](videos/ch04-08-nacos-consul.mp4)（4 分 13 秒） |
| 4.9 | [Docker 与 Kubernetes：从「能跑」到「能扩」](chapters/04-tools/09-docker-kubernetes.md) | [代码](code/04-tools/docker-k8s/) | [视频](videos/ch04-09-docker-kubernetes.mp4)（4 分 39 秒） |
| 4.10 | [可观测性：Prometheus、Grafana、ELK](chapters/04-tools/10-observability.md) | [代码](code/04-tools/observability/) | [视频](videos/ch04-10-observability.mp4)（4 分 47 秒） |
| 4.11 | [工具选型总表](chapters/04-tools/11-tool-selection.md) | [代码](code/04-tools/tool-selector/) | [视频](videos/ch04-11-tool-selection.mp4)（4 分 11 秒） |

### 第 5 章　分布式系统的核心问题 ✅

[本章导读](chapters/05-distributed/README.md)

| 小节 | 正文 | 代码 | 视频 |
| --- | --- | --- | --- |
| 5.1 | [CAP 与 BASE：为什么不能什么都要](chapters/05-distributed/01-cap-base.md) | [代码](code/05-distributed/cap-base/) | [视频](videos/ch05-01-cap-base.mp4)（4 分 04 秒） |
| 5.2 | [缓存一致性：穿透、击穿、雪崩，以及「先删缓存还是先改数据库」](chapters/05-distributed/02-cache-consistency.md) | [代码](code/05-distributed/cache-consistency/) | [视频](videos/ch05-02-cache-consistency.mp4)（4 分 06 秒） |
| 5.3 | [幂等：同一个请求来两次怎么办](chapters/05-distributed/03-idempotency.md) | [代码](code/05-distributed/idempotency/) | [视频](videos/ch05-03-idempotency.mp4)（4 分 54 秒） |
| 5.4 | [分布式事务：2PC、TCC、Saga、本地消息表、事务消息](chapters/05-distributed/04-distributed-transactions.md) | [代码](code/05-distributed/distributed-tx/) | [视频](videos/ch05-04-distributed-transactions.mp4)（4 分 45 秒） |
| 5.5 | [限流、熔断、降级：系统的「保险丝」](chapters/05-distributed/05-rate-limit-circuit-breaker.md) | [代码](code/05-distributed/resilience/) | [视频](videos/ch05-05-rate-limit-circuit-breaker.mp4)（4 分 49 秒） |
| 5.6 | [分布式 ID 与分布式锁](chapters/05-distributed/06-distributed-id-lock.md) | [代码](code/05-distributed/id-lock/) | [视频](videos/ch05-06-distributed-id-lock.mp4)（4 分 31 秒） |

### 第 6 章　贯穿实战：一个电商下单系统的十年演进 ✅

[本章导读](chapters/06-evolution/README.md)

| 小节 | 正文 | 代码 | 视频 |
| --- | --- | --- | --- |
| 6.1 | [第一天：一个单体就够了](chapters/06-evolution/01-day-one-monolith.md) | [代码](code/06-evolution/v1-monolith/) | [视频](videos/ch06-01-day-one-monolith.mp4)（4 分 13 秒） |
| 6.2 | [用户多了：加 Redis 缓存](chapters/06-evolution/02-add-redis.md) | [代码](code/06-evolution/v2-redis/) | [视频](videos/ch06-02-add-redis.mp4)（4 分 10 秒） |
| 6.3 | [下单慢了：加 Kafka 做异步](chapters/06-evolution/03-add-kafka.md) | [代码](code/06-evolution/v3-kafka/) | [视频](videos/ch06-03-add-kafka.mp4)（4 分 14 秒） |
| 6.4 | [团队大了：拆成微服务](chapters/06-evolution/04-microservices.md) | [代码](code/06-evolution/v4-microservices/) | [视频](videos/ch06-04-microservices.mp4)（4 分 15 秒） |
| 6.5 | [大促来了：限流、熔断、降级](chapters/06-evolution/05-big-sale.md) | [代码](code/06-evolution/v5-resilience/) | [视频](videos/ch06-05-big-sale.mp4)（3 分 54 秒） |
| 6.6 | [回顾：每一步为什么在「那个时候」做](chapters/06-evolution/06-retrospective.md) | [代码](code/06-evolution/retrospective/) | [视频](videos/ch06-06-retrospective.mp4)（3 分 14 秒） |

---

## 怎么使用这套教程

1. **按顺序读第 1 章**。它是后面所有章节的「判断标准」，先学会怎么想，再学具体技术。
2. **每节先看视频**（4 分钟左右），建立直觉；再读正文，理解细节。
3. **一定要把代码跑起来**。每个代码目录都有自己的 `README.md`，写了一条命令启动的方法和可以亲手试的请求。
4. **做每章最后的练习**。架构是「判断力」，只看不练很难真正掌握。

## 运行环境

- Docker 与 Docker Compose（推荐，所有例子都能一条命令启动）
- 如果想不用 Docker 直接运行：JDK 17 或更高版本 + Maven 3.9；Python 3.10 或更高版本

## 仓库结构

```
.
├── chapters/              # 正文（Markdown），每章一个目录，目录里的 README.md 是本章导读
│   ├── 01-methodology/    # 第 1 章 架构选型方法论
│   ├── 02-macro/          # 第 2 章 宏观架构
│   ├── 03-module/         # 第 3 章 模块级设计
│   ├── 04-tools/          # 第 4 章 中间件与工具
│   ├── 05-distributed/    # 第 5 章 分布式核心问题
│   └── 06-evolution/      # 第 6 章 电商系统演进实战
├── code/                  # 可运行的代码范例，结构和 chapters/ 一一对应
│   └── <章>/<小节>/       # 每个目录都有 java/、python/ 和 README.md，用到中间件的还有 docker-compose.yml
├── videos/                # 配音动画视频（MP4）和字幕（SRT），文件名 chXX-YY-主题.mp4
│   └── src/               # 生成视频的脚本：动画引擎 explainer.py + 每一节一个场景脚本
└── templates/             # ADR 等模板
```

## 关于视频

视频的动画、中文配音和字幕都是用代码自动生成的，生成脚本在 [`videos/src/`](videos/src/)。配音使用开源离线语音合成模型（MeloTTS 中文模型，通过 sherpa-onnx 运行），所以声音是合成的，不是真人录音。
