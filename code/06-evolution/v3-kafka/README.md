# v3 单体 + Redis + Kafka：装一套叫号系统（Java + Python）

对应正文：[6.3 下单慢了：加 Kafka 做异步](../../../chapters/06-evolution/03-add-kafka.md)

这一版就是 [v2-redis](../v2-redis/) 加了一个 Kafka，只改了一件事：**支付回调**。

| | v1 / v2 的支付回调 | v3 的支付回调 |
| --- | --- | --- |
| 做什么 | 改订单状态 + 加积分 + 发短信 + 建物流单，全部做完才返回 | 改订单状态 + 发一条「订单已支付」消息，马上返回 |
| 耗时 | 800 多毫秒 | 10 到 40 毫秒 |
| 物流接口挂了 | 支付回调失败，整个事务回滚 | 支付回调照常成功；物流消费者每秒重试，接口恢复后自动补上 |
| 积分、短信、物流 | 支付模块直接调用 | 三个 Kafka 消费者（三个消费组）各自处理，**幂等**：同一个事件来几次都只做一次 |

接口和 v2 完全一样，另外加了几个演示用的：

| 接口 | 作用 |
| --- | --- |
| `POST /payments/callback?mode=sync` | 走老路同步处理，只为对比响应时间。默认 `mode=async` |
| `POST /admin/orders/{id}/republish` | 把某个已支付订单的事件再发一次，验证消费者幂等 |
| `POST /admin/logistics?up=false` | 模拟物流公司接口挂掉；`up=true` 恢复 |
| `GET /stats` | 比 v2 多了 `consumers`：每个消费者处理了几条、跳过了几条重复的 |

和 v2 对比改了哪些地方：

```bash
diff -r ../v2-redis/python/app python/app
diff -r ../v2-redis/java/src java/src
```

## 一条命令启动

```bash
docker compose up --build
```

会启动 MySQL、Redis、Kafka、Java 版（http://localhost:8080）和 Python 版（http://localhost:8000）。
Kafka 第一次启动要等二三十秒，应用会等它健康检查通过再启动。

## 不用 Docker 运行应用

数据库仍然可以不装（Java 默认 H2，Python 默认 SQLite），但需要 Redis 和 Kafka。最省事的办法是只用 compose 起这两个：

```bash
docker compose up -d redis kafka          # Kafka 给宿主机的地址是 localhost:9094

# Java（JDK 17+，Maven 3.9）
cd java && KAFKA_SERVERS=localhost:9094 mvn spring-boot:run

# Python（3.10+）
cd python && pip install -r requirements.txt
KAFKA_SERVERS=localhost:9094 uvicorn app.main:app --port 8000
```

| 环境变量 | 默认值 | 作用 |
| --- | --- | --- |
| `KAFKA_SERVERS` | `localhost:9092` | Kafka 地址 |
| `TOPIC_ORDER_PAID` | `order-paid` | 「订单已支付」事件的主题，启动时自动创建（3 个分区） |
| `GROUP_PREFIX` | 空 | 消费组名前缀，组名 = 前缀 + `points` / `sms` / `logistics` |

> 两个版本连同一个 Kafka 时，`TOPIC_ORDER_PAID` 和 `GROUP_PREFIX` 要设成不同的值，不然 Java 的消费者会收到 Python 的订单事件。compose 里已经设好了。

## 一键体验

```bash
python scripts/demo.py                         # 测 Python 版
python scripts/demo.py http://localhost:8080   # 测 Java 版
```

实测输出（Python 版 + SQLite；Java 版 + H2、两个版本连 MySQL 8.4，结果都一样，只是毫秒数有出入）：

```
======== 1) 老办法：同步模式（?mode=sync），回调里把积分、短信、物流都做完 ========
  - 加积分                              9.8 ms
  - 发短信                            308.7 ms
  - 建物流单                           505.7 ms
  合计耗时 827.8 ms   duplicate=False

======== 2) 新办法：异步模式（默认），回调只改状态 + 发一条消息 ========
  - 发送「订单已支付」消息到 Kafka              61.1 ms
  合计耗时 67.1 ms   duplicate=False
  回调刚返回时：积分=59 短信条数=0 运单号=None
  547 ms 后：积分=59 短信条数=1 运单号=SF1797171147029872   ← 后台消费者做完了（最终一致）

======== 3) 支付平台重发了同一个回调：消息会再发一次，但消费者幂等，不会重复加积分、重复发短信 ========
  - 发送「订单已支付」消息到 Kafka              13.9 ms
  合计耗时 14.4 ms   duplicate=True
  重发前：积分=59 短信条数=1 运单号=SF1797171147029872
  重发后：积分=59 短信条数=1 运单号=SF1797171147029872   ← 一模一样

======== 4) 物流公司接口挂了：支付回调照样秒回，积分短信照常，物流消费者自己重试 ========
  回调耗时 8.5 ms
  3 秒后：积分=59 短信条数=1 运单号=None   ← 物流单还没有，消费者每秒重试一次
  接口恢复后 538 ms：积分=59 短信条数=1 运单号=SF1797171153710214   ← 自动补上了

======== 5) 连续 10 笔支付回调，同步 vs 异步的响应时间 ========
  sync ：平均   826.7 ms   最慢   839.3 ms
  async：平均     9.9 ms   最慢    16.7 ms

======== 6) 消费者计数器：processed 处理了几条，duplicatesSkipped 跳过了几条重复的 ========
  logistics  {'processed': 23, 'duplicatesSkipped': 2}
  points     {'processed': 23, 'duplicatesSkipped': 2}
  sms        {'processed': 23, 'duplicatesSkipped': 2}
```

几个值得注意的地方：

- 第 2 步第一次发消息要 60 毫秒左右，是生产者第一次连 Kafka、拉元数据；之后每次只要几毫秒。
- 第 2 步「回调刚返回时」积分已经有了、短信还没有：三个消费者各干各的，快的先做完。这就是**最终一致**。
- 第 4 步物流接口挂着的时候，应用日志里能看到物流消费者在重试：

  ```
  WARNING [consumers] [logistics] 处理事件 ORDER_PAID:3 失败（第 1 次），1 秒后重试：物流公司接口超时
  WARNING [consumers] [logistics] 处理事件 ORDER_PAID:3 失败（第 2 次），1 秒后重试：物流公司接口超时
  ```

## 手动看看 Kafka 里有什么

```bash
# 列出主题
docker compose exec kafka /opt/kafka/bin/kafka-topics.sh --bootstrap-server kafka:9092 --list

# 从头读 Python 版的「订单已支付」事件
docker compose exec kafka /opt/kafka/bin/kafka-console-consumer.sh --bootstrap-server kafka:9092 \
    --topic order-paid-python --from-beginning --property print.key=true

# 看三个消费组各自读到哪了（LAG 是还没处理的消息数）
docker compose exec kafka /opt/kafka/bin/kafka-consumer-groups.sh --bootstrap-server kafka:9092 \
    --describe --group python-logistics
```

物流接口挂着的时候看 `python-logistics` 这个组，`LAG` 会大于 0；恢复后回到 0。

## 目录结构（只列出和 v2 不同的）

```
v3-kafka/
├── docker-compose.yml                     # 新增 kafka 服务
├── scripts/demo.py
├── java/src/main/java/com/example/shop/
│   ├── event/OrderPaidEvent.java              # 新增：事件，eventId = "ORDER_PAID:" + 订单号
│   ├── event/EventPublisher.java              # 新增：发消息，等 Kafka 确认
│   ├── event/KafkaConfig.java                 # 新增：建主题、失败重试策略
│   ├── fulfillment/FulfillmentConsumers.java  # 新增：三个 @KafkaListener，三个消费组
│   ├── fulfillment/IdempotentRunner.java      # 新增：幂等消费（consumed_event 表）
│   ├── fulfillment/FulfillmentService.java    # 改动：拆成「调外部接口」和「写数据库」两半
│   ├── payment/PaymentService.java            # 改动：短事务 + 发消息就返回
│   └── common/AdminController.java            # 新增：重发事件、模拟物流挂掉
└── python/app/
    ├── events.py  consumers.py                    # 和 Java 的 event/、fulfillment/ 对应
    └── fulfillment.py  payment.py  main.py  db.py # 改动的地方同上
```
