# RabbitMQ 实战范例（Java + Python）

对应正文：[第 4 章 4.3 RabbitMQ 与 RocketMQ](../../../chapters/04-tools/03-rabbitmq-rocketmq.md)

同一套接口，分别用 **Java（Spring Boot 3 + Spring AMQP）** 和 **Python（FastAPI + aio-pika）** 实现，演示 RabbitMQ 最常用的四件事：

| 演示点 | 接口 | RabbitMQ 能力 | Java 代码 | Python 代码 |
| --- | --- | --- | --- | --- |
| 三种交换机的路由 | `POST /demo/routing`、`GET /received` | fanout / direct / topic 交换机，绑定与路由键 | `RabbitConfig.java` 的 `routingTopology` | `main.py` 的 `declare_topology` |
| 发布确认 + 退回 | 上面接口返回的 `confirmed`、`routed` | publisher confirm、mandatory | `Publisher.java` | `main.py` 的 `send()` |
| 手动确认 + 死信队列 | `POST /points`、`GET /points/{id}`、`GET /dead` | `basicAck` / `basicNack(requeue=false)`、死信交换机、`x-death` 消息头 | `Listeners.java` 的 `onPoints`、`onDead` | `main.py` 的 `on_points`、`on_dead` |
| 延迟队列：订单超时取消 | `POST /orders`、`POST /orders/{id}/pay`、`GET /orders/{id}` | 队列 TTL + 死信交换机 | `RabbitConfig.java` 的 `delayTopology`、`Listeners.java` 的 `onOrderTimeout` | `main.py` 的 `on_order_timeout` |

整个消息拓扑长这样（名字前面还有 `java.` 或 `py.` 前缀，让两个版本共用一个 RabbitMQ 互不干扰）：

```
order.fanout  ──(全部)──────────────→ q.sms、q.email
order.direct  ──(invoice)───────────→ q.invoice
              ──(points)────────────→ q.points ──(被拒绝)──→ dlx ──→ q.dead
order.topic   ──(order.paid.*)──────→ q.paid-all
              ──(order.*.cn)────────→ q.cn-all
              ──(order.#)───────────→ q.audit
order.delay   ──(order)─────────────→ q.order-delay（TTL 5 秒，没有消费者）
                                        └─(过期)──→ order.timeout ──→ q.order-timeout ──→ 检查并取消未付订单
```

## 一条命令启动

需要先安装 Docker。

```bash
docker compose up --build
```

看到两个应用都启动后：

- Java 版：http://localhost:8080
- Python 版：http://localhost:8000 （浏览器打开 http://localhost:8000/docs 可以直接点着试）
- **RabbitMQ 管理网页**：http://localhost:15672 （用户名、密码都是 `guest`）。强烈建议打开 Exchanges 和 Queues 两个页面，对照上面的拓扑图看一看。

## 一键体验所有效果

```bash
python scripts/demo.py                         # 测 Python 版
python scripts/demo.py http://localhost:8080   # 测 Java 版
```

实际运行的输出（两个版本结果一致）：

```
================================================================
1) 三种交换机的路由：同样是发消息，进了哪些队列由交换机类型和路由键决定
================================================================
发到 order.fanout   路由键 (空)                broker 确认=True  已进队列
发到 order.direct   路由键 invoice            broker 确认=True  已进队列
发到 order.direct   路由键 refund             broker 确认=True  没有匹配的队列，被退回！
发到 order.topic    路由键 order.paid.cn      broker 确认=True  已进队列
发到 order.topic    路由键 order.paid.us      broker 确认=True  已进队列
发到 order.topic    路由键 order.created.cn   broker 确认=True  已进队列
发到 order.topic    路由键 order.refund.jp    broker 确认=True  已进队列

队列 q.audit      收到 4 条：['order.paid.cn', 'order.paid.us', 'order.created.cn', 'order.refund.jp']
队列 q.cn-all     收到 2 条：['order.paid.cn', 'order.created.cn']
队列 q.email      收到 1 条：['(空)']
队列 q.invoice    收到 1 条：['invoice']
队列 q.paid-all   收到 2 条：['order.paid.cn', 'order.paid.us']
队列 q.sms        收到 1 条：['(空)']

================================================================
2) 手动确认 + 死信：处理成功就 ack，处理失败就 nack 且不重新入队 → 进死信队列
================================================================
发送 正常消息 +100 积分： {'confirmed': True, 'routed': True}
发送 毒消息   +999 积分： {'confirmed': True, 'routed': True}
发送 正常消息 +50 积分：  {'confirmed': True, 'routed': True}
用户 510982 的积分：150（100 + 50，毒消息没有生效）
死信队列收到：来自 java.q.points，原因 rejected，内容 {"userId":510982,"amount":999,"poison":true}

================================================================
3) 延迟队列：下单后 5 秒不付款自动取消（TTL + 死信交换机）
================================================================
下了两个订单：O3746901、O3746902，状态都是 UNPAID
2 秒后，O3746902 付款了： PAID
再等 4 秒……
订单 O3746901：CANCELLED（下单后 5007 毫秒被自动取消）
订单 O3746902：PAID（已付款，超时检查什么都没做）
```

几个值得注意的地方：

- **broker 确认 ≠ 进了队列**。路由键 `refund` 没有任何队列绑定，broker 照样回了确认（它确实收到了），但消息无处可去。如果发送时不设 `mandatory`，这条消息会被**悄悄丢掉**，你完全不知道。
- **`order.refund.jp` 只进了 `q.audit`**：它不是 `paid`，不匹配 `order.paid.*`；不是 `cn`，不匹配 `order.*.cn`；只有 `order.#` 能接住所有 `order.` 开头的消息。
- **毒消息没有卡住后面的消息**：它被拒绝后进了死信队列，后面那条 +50 照常处理。

## 手动试一试

```bash
# 发一条毒消息，再去管理网页的 Queues 页面看 q.dead 里多了一条
curl -X POST http://localhost:8000/points -H "Content-Type: application/json" \
     -d '{"userId":1,"amount":10,"poison":true}'
curl http://localhost:8000/dead

# 下单后什么都不做，6 秒后再查，状态变成 CANCELLED
curl -X POST http://localhost:8000/orders
curl http://localhost:8000/orders/O1234500

# 用命令行看所有队列里还有多少消息、有几个消费者
docker compose exec rabbitmq rabbitmqctl list_queues name messages consumers
```

## 不用 Docker 运行应用

先只启动 RabbitMQ（`docker compose up rabbitmq`），然后：

```bash
# Python（3.10+）
cd python
pip install -r requirements.txt
uvicorn app.main:app --port 8000

# Java（JDK 17+，Maven 3.9）
cd java
mvn spring-boot:run
```

环境变量：Java 用 `RABBIT_HOST`、`RABBIT_PORT`；Python 用 `RABBIT_URL`；两者都支持 `NAME_PREFIX`（名字前缀）和 `ORDER_TIMEOUT_MS`（订单超时毫秒数，默认 5000）。

> 注意：队列的参数（比如 TTL）一旦创建就不能改。如果你改了 `ORDER_TIMEOUT_MS` 重启后报 `PRECONDITION_FAILED`，先在管理网页里删掉 `q.order-delay` 队列再启动。

## 目录结构

```
rabbitmq/
├── docker-compose.yml          # RabbitMQ（带管理网页）+ Java 版 + Python 版
├── scripts/demo.py             # 一键体验脚本
├── java/                       # Spring Boot 3 + Spring AMQP
│   └── src/main/java/com/example/rabbitdemo/
│       ├── RabbitConfig.java   # 声明交换机、队列、绑定（含死信、延迟队列）
│       ├── Publisher.java      # 发布确认 + 退回
│       ├── Listeners.java      # 所有消费者：路由记录、积分（手动确认）、死信、订单超时
│       ├── Names.java / Store.java
│       └── ApiController.java  # 所有 HTTP 接口
└── python/                     # FastAPI + aio-pika
    └── app/main.py             # 拓扑声明、生产者、消费者、接口都在这一个文件里
```

## RocketMQ 呢？

正文里用文字和对比表讲了 RocketMQ 的事务消息、延迟消息和顺序消息。RocketMQ 至少要启动 NameServer、Broker 两个进程（5.x 推荐再加一个 Proxy），内存占用也大，为了让这个例子保持「一条命令、几百 MB 内存」，没有放进 docker-compose。想动手的话，可以按 RocketMQ 官网的 Docker 快速开始启动，Java 用 `rocketmq-spring-boot-starter` 或官方 5.x 客户端，Python 用 `rocketmq-python-client`。
