# 第 4 章　常用中间件与工具：何时引入，怎么选

> 本章每一节都有：正文、Java（Spring Boot）和 Python（FastAPI）两份可运行代码（用到中间件的都带 `docker-compose.yml`，一条命令启动）、一个配音动画视频。

## 本章导读：餐厅里的「专业设备」

第 2、3 章讲的是餐厅怎么分工、厨房怎么布置。这一章讲的是**设备**：冰柜、传菜窗口、叫号机、监控摄像头。

设备很好用，但每买一台都要花钱、占地方、要有人会用、坏了要有人修。新手最常见的错误有两个：

1. **什么都想上**：项目刚起步就把 Redis、Kafka、Elasticsearch、Kubernetes 全部搭起来，结果一半时间在运维中间件，业务没做完。
2. **该上的时候不上**：数据库已经被同一个商品详情查询打满了，还在硬撑；下单接口里同步调用了五个下游，一个慢了全都慢。

所以本章每一节都按同一个结构回答：

| 问题 | 你会得到什么 |
| --- | --- |
| 它是什么、解决什么问题 | 一个餐厅里的比喻 + 一个电商场景 |
| 什么时候该引入 | 信号清单（例如「同一批数据每秒被读几千次」「下单接口同步调用超过三个下游」） |
| 什么时候根本没必要 | 用数据库、用一个线程池、用一行配置就能解决的情况 |
| 和相似工具怎么选 | 对比表（Kafka vs RabbitMQ vs RocketMQ，MySQL vs PostgreSQL，Nacos vs Consul……） |
| 怎么用、有哪些坑 | 可运行代码 + 常见坑 + 检查清单 |

## 小节列表

| 小节 | 一句话 | 正文 | 代码 | 视频 |
| --- | --- | --- | --- | --- |
| 4.1 Redis | 放在内存里的「备菜台」：缓存、计数器、排行榜、分布式锁、限流 | [01-redis.md](./01-redis.md) | [redis](../../code/04-tools/redis/) | [ch04-01-redis.mp4](../../videos/ch04-01-redis.mp4) |
| 4.2 Kafka | 高吞吐的事件流平台：削峰、解耦、日志与数据管道 | [02-kafka.md](./02-kafka.md) | [kafka](../../code/04-tools/kafka/) | [ch04-02-kafka.mp4](../../videos/ch04-02-kafka.mp4) |
| 4.3 RabbitMQ 与 RocketMQ | 灵活路由、延迟和死信队列、事务消息：Kafka 之外怎么选 | [03-rabbitmq-rocketmq.md](./03-rabbitmq-rocketmq.md) | [rabbitmq](../../code/04-tools/rabbitmq/) | [ch04-03-rabbitmq-rocketmq.mp4](../../videos/ch04-03-rabbitmq-rocketmq.mp4) |
| 4.4 MySQL 与 PostgreSQL | 索引、事务隔离、乐观锁；读写分离和分库分表的时机 | [04-mysql-postgresql.md](./04-mysql-postgresql.md) | [rdbms](../../code/04-tools/rdbms/) | [ch04-04-mysql-postgresql.mp4](../../videos/ch04-04-mysql-postgresql.mp4) |
| 4.5 Elasticsearch | 倒排索引、商品搜索、日志分析；数据怎么从数据库同步过去 | [05-elasticsearch.md](./05-elasticsearch.md) | [elasticsearch](../../code/04-tools/elasticsearch/) | [ch04-05-elasticsearch.mp4](../../videos/ch04-05-elasticsearch.mp4) |
| 4.6 MongoDB | 结构多变的数据什么时候值得用文档数据库 | [06-mongodb.md](./06-mongodb.md) | [mongodb](../../code/04-tools/mongodb/) | [ch04-06-mongodb.mp4](../../videos/ch04-06-mongodb.mp4) |
| 4.7 Nginx 与 API 网关 | 反向代理、负载均衡、统一鉴权和限流：Nginx、Spring Cloud Gateway、Kong | [07-nginx-gateway.md](./07-nginx-gateway.md) | [gateway](../../code/04-tools/gateway/) | [ch04-07-nginx-gateway.mp4](../../videos/ch04-07-nginx-gateway.mp4) |
| 4.8 Nacos 与 Consul | 服务注册发现、健康检查、配置动态刷新 | [08-nacos-consul.md](./08-nacos-consul.md) | [registry-config](../../code/04-tools/registry-config/) | [ch04-08-nacos-consul.mp4](../../videos/ch04-08-nacos-consul.mp4) |
| 4.9 Docker 与 Kubernetes | 从「能跑」到「能扩」：镜像、编排、探针、自动扩容 | [09-docker-kubernetes.md](./09-docker-kubernetes.md) | [docker-k8s](../../code/04-tools/docker-k8s/) | [ch04-09-docker-kubernetes.mp4](../../videos/ch04-09-docker-kubernetes.mp4) |
| 4.10 可观测性 | 指标、日志、链路追踪：Prometheus、Grafana、ELK、OpenTelemetry | [10-observability.md](./10-observability.md) | [observability](../../code/04-tools/observability/) | [ch04-10-observability.mp4](../../videos/ch04-10-observability.mp4) |
| 4.11 工具选型总表 | 遇到什么问题先考虑什么工具，什么时候别用；电商各阶段该引入什么 | [11-tool-selection.md](./11-tool-selection.md) | [tool-selector](../../code/04-tools/tool-selector/) | [ch04-11-tool-selection.mp4](../../videos/ch04-11-tool-selection.mp4) |

## 本章怎么读

- **先读 4.1 Redis 和 4.2 Kafka。** 这两个是后端面试和实际项目里出现频率最高的中间件，后面第 5、6 章会反复用到。
- **4.3 到 4.6 按需读。** 消息队列选型看 4.3，数据库选型看 4.4，要做搜索看 4.5，数据结构经常变看 4.6。
- **4.7 到 4.10 是「系统拆开之后」才需要的设备。** 如果你的系统还是一个单体，读一遍知道它们是干什么的就够了，等第 2.10 节讲的拆分信号出现再细看。
- **最后一定读 4.11。** 它把前面十节压缩成一张表和一棵决策树，是以后做选型时最常翻的一页。

## 本章点名的工具一览

| 你遇到的问题 | 先考虑 | 备选 / 对比 |
| --- | --- | --- |
| 同一批数据被反复读，数据库扛不住 | Redis | 本地缓存 Caffeine、Memcached、Valkey |
| 下单流程同步调用太多下游，想异步、削峰 | Kafka | RabbitMQ、RocketMQ、Pulsar、Redis Stream |
| 需要延迟消息、复杂路由、事务消息 | RabbitMQ / RocketMQ | Kafka + 自建延迟方案 |
| 存核心业务数据 | MySQL / PostgreSQL | TiDB（数据量特别大时）、ShardingSphere（分库分表） |
| 全文搜索、按相关度排序、日志检索 | Elasticsearch | OpenSearch、数据库全文索引、Meilisearch |
| 数据结构多变、文档型数据 | MongoDB | MySQL JSON 列、PostgreSQL JSONB |
| 统一入口、负载均衡、鉴权限流 | Nginx + Spring Cloud Gateway | Kong、APISIX、Traefik、云厂商 SLB |
| 服务地址经常变、配置要动态改 | Nacos / Consul | Eureka、ZooKeeper、etcd、Apollo |
| 部署环境不一致、需要自动扩缩容 | Docker + Kubernetes | docker compose、云厂商托管容器服务 |
| 出了问题不知道哪里慢、哪里错 | Prometheus + Grafana、ELK、OpenTelemetry | SkyWalking、Jaeger、Loki |

## 学完本章，你应该能做到

- [ ] 说出每个工具解决的那一类问题，以及「没有它之前大家是怎么凑合的」
- [ ] 对每个工具，能列出至少两个「该引入」的信号和两个「不需要引入」的情况
- [ ] 在 Kafka、RabbitMQ、RocketMQ 之间，在 MySQL 和 PostgreSQL 之间，能根据场景给出选择和理由
- [ ] 把本章任意一个代码例子用 `docker compose up` 跑起来，并亲手复现正文里讲的那个坑

---

上一章：[第 3 章　模块级设计](../03-module/README.md) ｜ 下一章：[第 5 章　分布式系统的核心问题](../05-distributed/README.md)
