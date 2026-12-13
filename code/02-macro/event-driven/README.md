# 事件驱动范例：下单后发 OrderCreated 事件，库存、积分、通知各自订阅（Java + Python）

对应正文：[第 2 章 2.7 事件驱动架构](../../../chapters/02-macro/07-event-driven.md)

```
                                    ┌──────────────── Kafka ─────────────────┐
  POST /orders                      │  主题 order-events（3 个分区）           │
 ─────────────→ ┌──────────┐ 发布   │  ┌───┬───┬───┬───┬───┬───┬───┐        │
                │ 订单服务  │ ─────→ │  │ 1 │ 2 │ 3 │ 4 │ 5 │ 6 │ … │        │
                │  :8080   │        │  └───┴───┴───┴───┴───┴───┴───┘        │
                └──────────┘        └───┬───────────┬───────────┬───────────┘
                 只管发，不等           │ 消费组      │ 消费组      │ 消费组        （后来新加的）
                                ┌──────▼─────┐┌────▼──────┐┌───▼─────────┐  ┌─────────────┐
                                │  库存服务   ││ 积分服务   ││  通知服务    │  │  统计服务    │
                                │  :8081     ││ :8082     ││  :8083      │  │  :8084      │
                                │ 扣库存      ││ 加积分     ││ 发短信（慢）  │  │ 从头补读历史  │
                                └────────────┘└───────────┘└─────────────┘  └─────────────┘
```

| 服务 | 角色 | 做什么 | 消费组 |
| --- | --- | --- | --- |
| 订单服务 | `order` | `POST /orders`：存订单，发布 `OrderCreated` 事件，**立刻返回** | 不消费 |
| 库存服务 | `inventory` | 收到事件后扣库存 | `inventory-service` |
| 积分服务 | `points` | 收到事件后给用户加积分（每 10 元 1 分） | `points-service` |
| 通知服务 | `notification` | 收到事件后发短信，**故意每条慢 1 秒** | `notification-service` |
| 统计服务 | `analytics` | 上线很久后才加入，从最早的消息开始补读，统计历史销售额 | `analytics-service` |

为了少写重复代码，五个服务在同一个项目里，靠环境变量（Java 是 `APP_ROLE`，Python 是 `ROLE`）决定启动成哪个。
docker-compose 用同一个镜像启动多个容器，每个容器是独立的进程、独立的消费组，效果和五个独立项目一样。

- **Java**：Spring Boot + **Spring for Apache Kafka**（发送用 `KafkaTemplate`，接收用 `@KafkaListener`）
- **Python**：FastAPI + **aiokafka**

## 一条命令启动

```bash
docker compose --profile java up --build       # Java 版
# 或者
docker compose --profile python up --build     # Python 版
```

## 一键体验

```bash
python scripts/demo.py
```

实测输出（Python 版；Java 版相同，只是第一次下单因为建立连接会慢几百毫秒）：

```
1) 下一单：订单服务只发一个 OrderCreated 事件，库存、积分、通知各自订阅
  下单返回：ORD-dedc216c，订单服务内部耗时 48.5 ms
  [约 1 秒后] 库存服务已处理 1 条，库存 {'1': 98, '2': 50, '3': 20}
  [约 1 秒后] 积分服务已处理 1 条，积分 {'7': 19}
  [约 1 秒后] 通知服务已处理 1 条

2) 连下 5 单：通知服务每条要 1 秒，但下单接口一点都不慢
  5 次下单的耗时（毫秒）：[11.0, 9.6, 6.6, 11.7, 7.1]
  刚下完单时，通知服务只处理了 1 条：它在慢慢追，事件在 Kafka 里排队
  几秒后，通知服务处理到了 6 条：一条都没少

3) 积分服务「下线」（暂停消费），期间又下了 3 单
  下单全部成功。积分服务暂停中，已处理条数还是 6
  恢复后：已处理 9 条，用户 9 的积分 = 90（离线期间的 3 单都补上了）

4) 同一个事件被投递了两次：订阅者按 eventId 去重（幂等）
  库存服务跳过的重复事件：1 条；库存前后：{'1': 98, '2': 45, '3': 17} → {'1': 98, '2': 45, '3': 17}（没有重复扣）

5) 新加一个统计服务：从 Kafka 里补读全部历史事件
  统计服务还没启动。启动它：docker compose --profile java-analytics up -d（或 python-analytics），
  然后再运行一次本脚本，看它是不是把上线之前的订单也统计进去了。
```

然后启动统计服务（它是一个**全新的消费组**），不用改订单服务一行代码：

```bash
docker compose --profile java-analytics up -d --build     # 或 python-analytics
curl http://localhost:8084/state
# {"service":"analytics","processed":9,"duplicatesSkipped":1,"salesByProduct":{"1":199.0,"2":295.0,"3":900.0},"paused":false}
```

它一上线就把之前的 9 个订单全部统计了进去，还顺手跳过了那条重复事件。

## 手动试一试

```bash
# 下单
curl -X POST http://localhost:8080/orders -H "Content-Type: application/json" \
     -d '{"userId":7,"productId":1,"quantity":2,"amount":199}'

# 看每个服务的状态
curl http://localhost:8081/state     # 库存
curl http://localhost:8082/state     # 积分
curl http://localhost:8083/state     # 通知

# 让积分服务「下线」，下几单，再「上线」
curl -X POST http://localhost:8082/admin/pause
curl -X POST http://localhost:8082/admin/resume

# 真的停掉一个容器也一样：Kafka 记住了它消费到哪里（offset），重启后接着读。
# 注意：本范例的状态存在内存里，重启后之前的积分会清零，只会补上停机期间的新事件；真实项目会把状态存进数据库
docker compose --profile java stop java-points
docker compose --profile java start java-points

# 进 Kafka 看看：每个消费组读到了哪里、还剩多少没读（LAG 一列）
docker compose exec kafka /opt/kafka/bin/kafka-consumer-groups.sh --bootstrap-server localhost:9092 --describe --all-groups

# 直接看主题里的原始消息
docker compose exec kafka /opt/kafka/bin/kafka-console-consumer.sh --bootstrap-server localhost:9092 \
     --topic order-events --from-beginning --property print.key=true
```

## 不用 Docker 运行

先启动一个 Kafka，让 `localhost:9094` 可以连上（或用环境变量 `KAFKA_BOOTSTRAP` 指定地址），然后每个角色开一个终端：

```bash
# Java（JDK 17+）
cd java && mvn -q package -DskipTests
APP_ROLE=order        PORT=8080 java -jar target/event-driven-demo-1.0.0.jar
APP_ROLE=inventory    PORT=8081 java -jar target/event-driven-demo-1.0.0.jar
APP_ROLE=points       PORT=8082 java -jar target/event-driven-demo-1.0.0.jar
APP_ROLE=notification PORT=8083 java -jar target/event-driven-demo-1.0.0.jar

# Python（3.12）
cd python && pip install -r requirements.txt
ROLE=order        uvicorn app.main:app --port 8080
ROLE=inventory    uvicorn app.main:app --port 8081
ROLE=points       uvicorn app.main:app --port 8082
ROLE=notification uvicorn app.main:app --port 8083
```

## 目录结构

```
event-driven/
├── docker-compose.yml
├── scripts/demo.py
├── java/src/main/java/com/example/events/
│   ├── OrderCreated.java            # 事件的样子
│   ├── OrderController.java         # 订单服务：存订单 + 发事件
│   ├── Subscriber.java              # 订阅者公共部分：解析、按 eventId 去重
│   ├── InventorySubscriber.java     # @KafkaListener(groupId = "inventory-service")
│   ├── PointsSubscriber.java
│   ├── NotificationSubscriber.java  # 每条慢 1 秒
│   ├── AnalyticsSubscriber.java     # 后来新加的订阅者
│   ├── SubscriberController.java    # /state、/admin/pause、/admin/resume
│   └── KafkaTopicConfig.java        # 创建 3 个分区的主题
└── python/app/main.py               # 同样的五个角色，在一个文件里
```

## 这个范例故意简化的地方

| 简化 | 真实项目 | 正文哪里讲 |
| --- | --- | --- |
| 订单存在内存，「存订单」和「发事件」不是原子的 | 数据库 + **Outbox（本地消息表）**，或用 **Debezium** 读数据库变更日志发事件 | 2.7.6 |
| 去重用内存里的 Set | 数据库里一张「已处理事件」表，eventId 加唯一索引 | 2.7.6 |
| 处理失败只打日志 | 重试几次后放进**死信队列**（DLQ），Spring Kafka 有 `DefaultErrorHandler` + `DeadLetterPublishingRecoverer` | 2.7.6 |
| 单节点 Kafka、1 个副本 | 至少 3 个 broker、3 个副本、`min.insync.replicas=2` | 4.2 |
| 事件格式靠约定 | 用 **Schema Registry**（Avro / Protobuf / JSON Schema）管理事件格式和兼容性 | 2.7.6 |
