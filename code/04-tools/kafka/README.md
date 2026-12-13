# Kafka 实战范例（Java + Python）

对应正文：[第 4 章 4.2 Kafka](../../../chapters/04-tools/02-kafka.md)

场景是电商的**订单事件**：订单服务把「已下单 CREATED / 已支付 PAID / 已发货 SHIPPED」三种事件发到 Kafka 的 `order-events` topic，下游有两个服务各自订阅：

- **积分服务**（消费组 `points-service`，组里 2 个消费者）：订单支付后给用户加积分。演示手动提交 offset、幂等消费、重试和死信。
- **通知服务**（消费组 `notify-service`，组里 1 个消费者）：每个事件都发一条通知。用来证明「不同消费组各收一遍」和「同一订单的事件不乱序」。

同一套接口，分别用 **Java（Spring Boot 3 + spring-kafka）** 和 **Python（FastAPI + confluent-kafka）** 实现：

| 演示点 | 接口 | Kafka 能力 | Java 代码 | Python 代码 |
| --- | --- | --- | --- | --- |
| 生产者、按 key 分区 | `POST /orders`、`POST /orders/{id}/events` | key = 订单号，`acks=all`，幂等生产者 | `OrderEventProducer.java` | `main.py` 的 `send()` |
| 分区内有序 | `POST /demo/burst`、`GET /orders/{id}/timeline` | 同一 key 进同一分区 | `NotifyConsumer.java` | `consumers.py` 的 `NotifyConsumer` |
| 消费者组 | `GET /stats` | 同组分摊分区，不同组各自消费 | `PointsConsumer.java`（`concurrency = "2"`） | `main.py` 里启动的两个 `PointsConsumer` 线程 |
| offset 手动提交、重复投递 | `demo: "redeliver"` | 处理完才提交；没提交就会再投递 | `PointsConsumer.java`（`ack.nack`） | `consumers.py`（`consumer.seek`） |
| 幂等消费 | `GET /users/{id}/points` | 按 `eventId` 去重 | `PointsConsumer.java` | `consumers.py` 的 `process()` |
| 重试 + 死信 | `demo: "poison"`、`GET /dlt` | 重试 2 次后转发到 `order-events.DLT` | `KafkaConfig.java`（`DefaultErrorHandler` + `DeadLetterPublishingRecoverer`） | `consumers.py` 的 `handle()` |

## 一条命令启动

需要先安装 Docker。

```bash
docker compose up --build
```

`docker-compose.yml` 里的 Kafka 是 **KRaft 模式的单节点**：一个进程同时担任 broker（存消息）和 controller（管元数据），不再需要 ZooKeeper。第一次会下载镜像、编译 Java 项目，需要几分钟。看到两个应用都启动后：

- Java 版：http://localhost:8080
- Python 版：http://localhost:8000 （浏览器打开 http://localhost:8000/docs 可以直接点着试每个接口）

两个版本共用一个 Kafka，用 `TOPIC_PREFIX` 把各自的 topic 和消费组隔开：Java 版用 `java.order-events`，Python 版用 `py.order-events`。

## 一键体验所有效果

再开一个终端（只用 Python 标准库，不需要装任何东西）：

```bash
python scripts/demo.py                         # 测 Python 版
python scripts/demo.py http://localhost:8080   # 测 Java 版
```

实际运行的输出（两个版本结果一致，订单号和分区号每次会不同）：

```
================================================================
1) 分区与顺序：6 个订单，每个订单依次发 下单 → 支付 → 发货（不同订单的事件交错着发）
================================================================
订单 O6916800 → 分区 2
订单 O6916801 → 分区 2
订单 O6916802 → 分区 1
订单 O6916803 → 分区 1
订单 O6916804 → 分区 1
订单 O6916805 → 分区 0

通知服务按什么顺序收到每个订单的事件：
订单 O6916800（分区 2）：CREATED → PAID → SHIPPED
订单 O6916801（分区 2）：CREATED → PAID → SHIPPED
...
同一个订单的 key 相同 → 落在同一个分区 → 顺序和发送时一致。

================================================================
2) 消费者组：积分服务（2 个消费者）和通知服务（1 个消费者）各自完整地收一遍
================================================================
积分服务各消费者处理过的分区：{'points-0': [2], 'points-1': [0, 1]}
积分服务收到 18 条，通知服务收到 18 条
用户 596967 的积分：600（6 个订单 × 每单 100 = 600）

================================================================
3) 重复投递 + 幂等消费：处理完还没提交 offset 就「崩溃」，消息会被再投递一次
================================================================
这次收到 2 条（同一条消息来了两次），真正处理 1 条，按 eventId 跳过重复 1 条
用户 596968 的积分：300（支付 300，加 300，没有加两遍）

对照组：同样的情况，但消费者不做幂等检查
用户 596969 的积分：600（支付 300，却加了 600！）

================================================================
4) 重试 + 死信：一条永远处理不了的「毒消息」
================================================================
处理失败 3 次（第 1 次 + 重试 2 次），然后被转进死信 topic
死信里的最新一条：key=O6916808，错误原因：订单 O6916808 的数据有问题，无法计算积分
毒消息之后的新订单照常处理，用户 596967 的积分：605（600 + 5）
一条坏消息没有卡住整个分区。
```

> 刚启动后第一次运行，你可能还会看到一行「积分服务已跳过重复 N 条」。这是因为两个消费者先后加入消费组，分区被重新分配（叫**再平衡**），前一个消费者没来得及提交 offset 的消息被新的消费者又消费了一遍。这正是真实生产环境里重复消费最常见的来源，幂等把它们挡住了。

## 手动试一试

```bash
# 下单（看返回里的 partition 和 offset）
curl -X POST http://localhost:8000/orders -H "Content-Type: application/json" -d '{"userId":1,"amount":99}'

# 支付（把上一步返回的 orderId 填进来）
curl -X POST http://localhost:8000/orders/O1234500/events -H "Content-Type: application/json" \
     -d '{"type":"PAID","userId":1,"amount":99}'

# 看积分、统计、死信
curl http://localhost:8000/users/1/points
curl http://localhost:8000/stats
curl http://localhost:8000/dlt
```

### 用 Kafka 自带的命令行看看里面发生了什么

```bash
# 列出所有 topic
docker compose exec kafka /opt/kafka/bin/kafka-topics.sh --bootstrap-server localhost:9092 --list

# 看 topic 有几个分区、每个分区的 leader 是谁
docker compose exec kafka /opt/kafka/bin/kafka-topics.sh --bootstrap-server localhost:9092 \
  --describe --topic py.order-events

# 看消费组的进度：CURRENT-OFFSET 是提交到哪了，LOG-END-OFFSET 是最新消息在哪，LAG 是还差多少条没消费
docker compose exec kafka /opt/kafka/bin/kafka-consumer-groups.sh --bootstrap-server localhost:9092 \
  --describe --group py.points-service

# 从头读一遍 topic 里的消息（带上 key 和分区号）
docker compose exec kafka /opt/kafka/bin/kafka-console-consumer.sh --bootstrap-server localhost:9092 \
  --topic py.order-events --from-beginning --property print.key=true --property print.partition=true
```

**LAG（积压）** 是 Kafka 运维里最重要的一个数字：持续变大说明消费者处理不过来，要么加消费者（不能超过分区数），要么优化消费逻辑。

## 不用 Docker 运行应用

先按 `docker-compose.yml` 只启动 Kafka（`docker compose up kafka`），然后：

```bash
# Python（3.10+）
cd python
pip install -r requirements.txt
uvicorn app.main:app --port 8000

# Java（JDK 17+，Maven 3.9）
cd java
mvn spring-boot:run
```

环境变量：`KAFKA_BOOTSTRAP`（默认 `localhost:9092`）、`TOPIC_PREFIX`（Java 默认 `java.`，Python 默认 `py.`）。

## 目录结构

```
kafka/
├── docker-compose.yml          # Kafka（KRaft 单节点）+ Java 版 + Python 版
├── scripts/demo.py             # 一键体验脚本
├── java/                       # Spring Boot 3 + spring-kafka
│   └── src/main/java/com/example/kafkademo/
│       ├── KafkaConfig.java           # 建 topic；手动提交 + 重试 + 死信的配置
│       ├── OrderEventProducer.java    # 生产者：key = 订单号
│       ├── PointsConsumer.java        # 积分服务：消费者组、幂等、模拟重复投递、毒消息
│       ├── NotifyConsumer.java        # 通知服务：另一个消费组，记录消费顺序
│       ├── DeadLetterConsumer.java    # 读死信 topic
│       ├── Topics.java / OrderEvent.java / Stats.java
│       └── ApiController.java         # 所有 HTTP 接口
└── python/                     # FastAPI + confluent-kafka
    └── app/
        ├── main.py             # 生产者、建 topic、HTTP 接口
        └── consumers.py        # 三个消费者线程（积分、通知、死信）
```

## 两个版本的实现差异（值得一看）

- **重试的位置**：Java 版交给 spring-kafka 的 `DefaultErrorHandler`，它的做法是把读取位置退回到失败的那条消息，隔 500 毫秒重新投递；Python 版在消费线程里原地循环重试。两者效果一样：重试期间不会去处理同一分区后面的消息，所以**不会打乱顺序**，代价是这段时间这个分区停住了。
- **模拟「没提交就崩溃」**：Java 用 `ack.nack(...)`，Python 用 `consumer.seek(...)`，都是把读取位置退回到这条消息。重启后的重新消费、再平衡后的重新消费，本质上都是这件事。
- **幂等记录放在哪**：演示放在内存里，进程重启就没了。真实项目必须放在数据库里（比如一张 `processed_event(event_id 主键)` 表），并且和业务更新放在**同一个事务**里提交。
