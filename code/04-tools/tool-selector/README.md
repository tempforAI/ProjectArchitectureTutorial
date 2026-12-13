# 工具选型小助手（Java / Python）

对应正文：[第 4 章 4.11 工具选型总表](../../../chapters/04-tools/11-tool-selection.md)

把 4.1 到 4.10 节讲过的工具，整理成一张「遇到什么问题 → 先考虑什么 → 什么时候别用」的表，再写成一个小小的命令行工具：

- 打印**选型总表**；
- 按「小面馆 → 大餐厅 → 连锁店」打印**每个阶段该引入的工具**；
- **交互式问答**：先选系统所处的阶段，再回答 17 个「你有没有遇到这个问题」，它告诉你哪些工具现在就值得上，哪些问题虽然有、但可以先用更简单的办法顶一顶。

这不是什么智能算法，就是把正文里的判断规则写成了数据。它的价值在于逼你**先说清楚问题，再挑工具**。

## 目录

```
tool-selector/
├── tools.tsv                  选型数据（Java 版和 Python 版共用，用制表符分隔，可以用表格软件打开编辑）
├── java/ToolSelector.java     单文件，JDK 17+ 直接运行
└── python/tool_selector.py    单文件，Python 3.10+，只用标准库
```

`tools.tsv` 每一行的字段：

| 字段 | 含义 | 例子 |
| --- | --- | --- |
| 领域 | 工具大类 | 缓存 |
| 最早阶段 | 1 小面馆、2 大餐厅、3 连锁店 | 2 |
| 遇到什么问题 | 同时也是问答时的问题 | 同样的数据被反复读取，数据库读压力大、接口慢？ |
| 先考虑 | 首选工具 | Redis |
| 备选 | 其他选择 | 本地缓存 Caffeine；Memcached |
| 什么时候别用 | 反面信号 | 数据要求强一致；QPS 很低、加索引就能解决 |
| 还没到这个阶段时 | 更简单的替代办法 | 先加索引、优化 SQL，热点数据用本地缓存 |
| 正文 | 对应的小节 | 01-redis.md |

## 运行

不需要 Maven，不需要安装任何依赖。

```bash
# Python
cd python
python tool_selector.py              # 交互式问答
python tool_selector.py table        # 选型总表
python tool_selector.py stage        # 各阶段的工具清单
python tool_selector.py search 慢    # 按关键词查

# Java（两个版本的参数、输出完全一样）
cd java
java ToolSelector.java
java ToolSelector.java table
java ToolSelector.java stage
java ToolSelector.java search 慢
```

> Java 版在命令行参数里传中文时，如果终端不是 UTF-8 环境会变成乱码，先执行 `export LANG=C.UTF-8`。

非交互方式（方便写进脚本、团队讨论时快速对比）：`ask 阶段 答案串`，答案串按问题顺序，每个字符是 `y`（是）、`n`（否）或 `-`（跳过）：

```bash
python tool_selector.py ask 2 yynnynnnnynynnyny
java ToolSelector.java ask 2 yynnynnnnynynnyny
```

## 输出示例

### 各阶段的工具清单

```

阶段 1  小面馆：单体应用，一两台机器
  + MySQL / PostgreSQL                      数据库
  + Nginx                                   入口
  + Docker + Compose                        部署

阶段 2  大餐厅：拆成几个服务
  + Redis                                   缓存
  + RabbitMQ / RocketMQ                     消息
  + RocketMQ 延时消息 / RabbitMQ 死信       消息
  + Elasticsearch                           搜索
  + MongoDB                                 数据库
  + API 网关：Spring Cloud Gateway / APISIX 入口
  + Nacos / Consul                          服务治理
  + Nacos / Apollo                          服务治理
  + Prometheus + Grafana                    可观测性
  + Loki / ELK                              可观测性

阶段 3  连锁店：几十个服务，要弹性
  + Kafka                                   消息
  + Kubernetes（云托管）                    部署
  + OpenTelemetry + Jaeger / SkyWalking     可观测性

说明：每个阶段在前一阶段的基础上增加，「+」表示这个阶段新引入的工具。
```

### 问答结果

场景：一个已经拆成几个服务的电商系统（阶段 2），遇到了「数据库读压力大」「需要分布式锁和计数」「订单超时取消」「每个服务各写一遍鉴权」「改配置要发版」「不知道系统健不健康」「不知道跨服务慢在哪」这几个问题：

```

你的系统：阶段 2（大餐厅：拆成几个服务）

=== 现在就值得引入（6 项）===
  [缓存] Redis
      因为：同样的数据被反复读取，数据库读压力大、接口慢？
      慎用：数据要求强一致；QPS 很低、加索引就能解决
      详见：chapters/04-tools/01-redis.md
  [缓存] Redis
      因为：需要分布式锁、计数器、排行榜、限流这类共享状态？
      慎用：锁失效会造成资损的场景，不能只靠 Redis 锁，要再加数据库唯一约束兜底
      详见：chapters/04-tools/01-redis.md
  [消息] RocketMQ 延时消息 / RabbitMQ 死信
      因为：订单超时自动取消、定时提醒这类延迟任务？
      慎用：任务量很小，几分钟的误差可以接受
      详见：chapters/04-tools/03-rabbitmq-rocketmq.md
  [入口] API 网关：Spring Cloud Gateway / APISIX
      因为：多个服务都要做鉴权、限流、路由，每个服务各写一遍？
      慎用：只有一个单体应用；服务只有两三个
      详见：chapters/04-tools/07-nginx-gateway.md
  [服务治理] Nacos / Apollo
      因为：改个开关、阈值就要发版，几十个实例配置还不一致？
      慎用：配置一年改不了几次
      详见：chapters/04-tools/08-nacos-consul.md
  [可观测性] Prometheus + Grafana
      因为：不知道系统健不健康，出了问题用户比你先知道？
      慎用：几乎都需要，只是规模不同
      详见：chapters/04-tools/10-observability.md

=== 有这个问题，但可以先缓一缓（1 项）===
  [可观测性] OpenTelemetry + Jaeger / SkyWalking：一般到阶段 3 才值得
      先这样做：日志里带上 traceId
```

注意最后一项：系统还只有几个服务时，「不知道慢在哪」先靠日志里带 traceId 来查，等服务多了再上完整的链路追踪。

### 按关键词查

```
$ python tool_selector.py search 慢
包含「慢」的条目：3 个
  - 同样的数据被反复读取，数据库读压力大、接口慢？
      → Redis（详见 01-redis.md）
  - 一个操作完成后要通知很多下游，同步调用又慢又耦合？
      → RabbitMQ / RocketMQ（详见 03-rabbitmq-rocketmq.md）
  - 一次请求经过好几个服务，慢了不知道慢在哪？
      → OpenTelemetry + Jaeger / SkyWalking（详见 10-observability.md）
```

## 测试记录

`table`、`stage`、`search 慢`、`search redis`、四组不同的 `ask` 参数，以及一次模拟键盘输入的交互式问答，Java 版和 Python 版的输出逐字节对比完全一致（用 `diff` 比较）。

## 自己动手

- 把 `tools.tsv` 复制一份，按你们团队的技术栈改：比如公司统一用 Pulsar 而不是 Kafka，就改「先考虑」那一列；
- 加上你们自己踩过坑的「什么时候别用」；
- 团队讨论要不要引入一个新工具时，每个人先各自跑一遍问答，再比较结果的差异，分歧点往往就是需要讨论的地方。
