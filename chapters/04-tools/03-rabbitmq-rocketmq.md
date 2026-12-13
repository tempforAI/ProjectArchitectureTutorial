# 4.3 RabbitMQ 与 RocketMQ：Kafka 之外的消息队列怎么选

> 📺 配套视频：[videos/ch04-03-rabbitmq-rocketmq.mp4](../../videos/ch04-03-rabbitmq-rocketmq.mp4) ｜ 💻 代码：[code/04-tools/rabbitmq](../../code/04-tools/rabbitmq/)（Java 和 Python 各一份，`docker compose up --build` 一条命令启动）

上一节讲了 Kafka：一本按 key 分区、可以回放的流水账本，吞吐极高。但它有几件事做得不好：**按规则把消息分发到不同的地方**、**让某一条消息 30 分钟后再投递**、**保证「写数据库」和「发消息」同时成功**。这一节的两位主角，正好各自擅长这些事。

学完这一节，你应该能回答：

1. RabbitMQ 的交换机、队列、绑定、路由键是什么？四种交换机分别怎么用？
2. RabbitMQ 怎么做到消息不丢？死信队列和延迟队列是怎么回事？
3. RocketMQ 的**事务消息、延迟消息、顺序消息**解决了什么问题？
4. **什么时候该引入 RabbitMQ / RocketMQ，什么时候根本没必要？**
5. Kafka、RabbitMQ、RocketMQ、Pulsar、Redis Stream，到底怎么选？

---

## 4.3.1 一句话认识它们：传菜口的「分拣员」和中央「调度台」

继续用饭馆打比方。上一节，Kafka 是后厨墙上的**流水账本**：所有单子按顺序记下来，各个档口拿着书签自己读，读完不撕。

**RabbitMQ 像传菜口的分拣员**。服务员不直接把单子交给某个档口，而是交给分拣员，分拣员按墙上贴的规则分发：

- 「凉菜」的单子放进凉菜间的取单盘；
- 「所有饮料」放进吧台的取单盘；
- 「VIP 包间的任何单子」再抄一份放进经理的取单盘。

每个档口从自己的盘子里**取走**单子，做完了单子就扔掉。分拣员不记流水账，盘子空了就是空了。

| 饭馆 | RabbitMQ | 一句话解释 |
| --- | --- | --- |
| 交单子的服务员 | **Producer（生产者）** | 发消息的程序 |
| 分拣员 | **Exchange（交换机）** | 消息先到这里，它按规则决定送去哪些队列。**它自己不存消息** |
| 各档口的取单盘 | **Queue（队列）** | 真正存消息的地方，消费者从这里取 |
| 墙上贴的分拣规则 | **Binding（绑定）** | 「交换机 X 上，满足条件 Y 的消息，送到队列 Z」 |
| 单子上写的类别「凉菜」「饮料.热」 | **Routing Key（路由键）** | 生产者发消息时贴的标签，交换机按它匹配绑定 |
| 档口的厨师 | **Consumer（消费者）** | 从队列取消息处理 |
| 厨师说「这单我做完了」 | **Ack（确认）** | 消费者确认后，消息才从队列里删掉 |

**RocketMQ 像中央调度台**。它和 Kafka 一样有流水账（消息按时间保留、可以回放），但多了几个专为交易设计的功能：

- **预订单（事务消息）**：先挂一张「待确认」的单子，后厨看不到；收银确认付款成功了，单子才正式生效；付款失败，单子作废。
- **定时提醒（延迟消息）**：「30 分钟后提醒我看看 3 号桌付钱没有」，到点才出现在后厨。
- **同桌顺序（顺序消息）**：同一桌的单子保证按顺序做。

记住这个画面：**Kafka 是账本，RabbitMQ 是分拣员，RocketMQ 是带预订和定时功能的调度台。**

---

## 4.3.2 三者的定位，先看一张表

| | Kafka | RabbitMQ | RocketMQ |
| --- | --- | --- | --- |
| 出身 | LinkedIn，日志收集 | 金融行业，实现 AMQP 协议 | 阿里巴巴，支撑双十一交易 |
| 核心模型 | 分区日志，消费者按 offset 读 | 交换机 + 队列，消费确认后删除 | Topic + 队列（类似分区），按 offset 读 |
| 吞吐量（单节点量级） | 几十万到百万条/秒 | 几万条/秒（持久化消息） | 十万条/秒级 |
| 延迟 | 毫秒级（攒批会稍高） | **很低**，常在 1 毫秒以内 | 毫秒级 |
| 消息消费后 | 保留，可回放 | **删除** | 保留，可回放 |
| 路由能力 | 只有 topic + 分区 | **最强**：四种交换机、通配符 | topic + tag 过滤 |
| 延迟消息 | 不支持 | TTL + 死信 / 插件 | **原生支持**（5.x 任意时间） |
| 事务消息（数据库 + 消息一致） | 不直接支持 | 不支持 | **原生支持** |
| 消费失败自动重试 + 死信 | 要自己做（spring-kafka 帮你做了） | 死信交换机，重试要自己配 | **内置**：自动重试 16 次，再进死信队列 |
| 主要语言生态 | 全语言，大数据生态最强 | 全语言，客户端最成熟 | Java 最好，其他语言在追赶 |
| 运维复杂度 | 中 | **低** | 中 |

一句话：**Kafka 拼吞吐和生态，RabbitMQ 拼灵活和简单，RocketMQ 拼业务功能**。

---

## 4.3.3 RabbitMQ 核心概念

### 消息是怎么走的

```mermaid
flowchart LR
    P[生产者] -->|消息 + 路由键| X{{交换机}}
    X -->|绑定规则 1| Q1[(队列 A)]
    X -->|绑定规则 2| Q2[(队列 B)]
    Q1 --> C1[消费者 1]
    Q2 --> C2[消费者 2]
    Q2 --> C3[消费者 3]
```

关键的两点：

1. **生产者永远只把消息发给交换机**，不直接发给队列。发给谁，由交换机按绑定规则决定。（发到空字符串名字的「默认交换机」时，路由键就是队列名，看起来像直接发给队列，本质还是交换机。）
2. **一个队列可以有多个消费者**，它们**轮流**拿消息（每条消息只给其中一个），这叫**竞争消费者**模式，用来提高处理速度。想让多个系统**都**收到同一条消息，就给每个系统建一个队列，都绑到同一个交换机上。

和 Kafka 对照一下：RabbitMQ 的「一个队列 + 多个消费者」相当于 Kafka 的「一个消费者组」；RabbitMQ 的「多个队列绑同一个交换机」相当于 Kafka 的「多个消费者组」。

### 四种交换机

| 类型 | 匹配规则 | 比喻 | 典型用途 |
| --- | --- | --- | --- |
| **fanout**（扇出） | 不看路由键，绑定的队列**每个都发一份** | 广播：每个档口都放一张 | 订单支付后，短信、邮件、积分都要知道 |
| **direct**（直连） | 路由键和绑定键**完全相等** | 按档口名字精确投递 | 按任务类型分发：`invoice` 去开票队列，`points` 去积分队列 |
| **topic**（主题） | 按**通配符**匹配：`*` 匹配一个单词，`#` 匹配零个或多个单词，单词之间用 `.` 分隔 | 按规则分拣：「所有饮料.*」「*.VIP」 | 多维度订阅：`order.paid.cn` 既能被「所有支付」也能被「所有中国区」订阅 |
| **headers** | 按消息头里的字段匹配，不看路由键 | 按单子上的多个属性分拣 | 很少用，topic 基本能代替 |

topic 交换机最灵活，举个本节代码里的例子。三个队列的绑定是：

| 队列 | 绑定键 | 意思 |
| --- | --- | --- |
| `q.paid-all` | `order.paid.*` | 所有地区的支付事件 |
| `q.cn-all` | `order.*.cn` | 中国区的所有订单事件 |
| `q.audit` | `order.#` | 所有订单事件（审计用） |

发 4 条消息，结果是：

| 路由键 | 进了哪些队列 |
| --- | --- |
| `order.paid.cn` | `q.paid-all`、`q.cn-all`、`q.audit`（三个都匹配） |
| `order.paid.us` | `q.paid-all`、`q.audit` |
| `order.created.cn` | `q.cn-all`、`q.audit` |
| `order.refund.jp` | 只有 `q.audit` |

这种「按多个维度订阅」的能力，Kafka 做不到：在 Kafka 里你要么拆很多 topic，要么让消费者把所有消息都读一遍再自己过滤。

### 其他几个概念

- **Connection 和 Channel**：程序和 RabbitMQ 之间建一条 TCP 连接（Connection），在连接里开多个轻量的通道（Channel）收发消息。建连接很贵，开通道很便宜。经验是：一个应用一两条连接，每个线程用自己的通道。
- **Virtual Host（虚拟主机）**：一个 RabbitMQ 里可以划分多个互相隔离的「小 RabbitMQ」，各有自己的交换机、队列和权限。常用来隔离不同环境或不同业务。
- **三种队列类型**：
  - **Classic（经典队列）**：默认类型，单节点。
  - **Quorum（仲裁队列）**：基于 Raft 共识算法，在 3 或 5 个节点上复制，**生产环境要高可用就用它**。RabbitMQ 4.0 已经移除了旧的「镜像队列」，仲裁队列是唯一的高可用选择。
  - **Stream（流）**：RabbitMQ 3.9 加入，类似 Kafka 的只追加日志，可以回放。量不大又想要回放时可以考虑，但生态远不如 Kafka。

---

## 4.3.4 什么时候该引入 RabbitMQ，什么时候别引入

### 该引入的信号

| 信号 | 例子 | RabbitMQ 怎么帮你 |
| --- | --- | --- |
| **需要按规则把消息分发到不同处理者** | 不同地区、不同类型的订单交给不同的服务；某些事件要额外抄送审计 | topic / direct 交换机，加一条绑定就能改变路由，生产者不用改 |
| **后台任务队列** | 生成报表、发邮件、图片压缩、导出 Excel，多个工作进程抢着干 | 一个队列多个消费者，天然负载均衡；`prefetch` 控制每个人手里同时有几个任务 |
| **对延迟敏感、量中等** | 每秒几千条，希望消息几毫秒内就被处理 | RabbitMQ 不攒批，延迟比 Kafka 低 |
| **需要延迟 / 定时处理，但量不大** | 下单 30 分钟未付款自动取消 | TTL + 死信交换机，或延迟消息插件 |
| **需要请求 / 应答（RPC）式的异步调用** | 发一个任务，等结果从另一个队列回来 | `reply_to` + `correlation_id` 是 AMQP 自带的模式 |
| **团队小、想要简单** | 三五个人的团队，没人有精力研究 Kafka 的分区和再平衡 | 一个 Docker 镜像，自带管理网页，概念少 |

### 不该引入（或者先别急着引入）的情况

| 情况 | 为什么 | 更合适的做法 |
| --- | --- | --- |
| **量很大**：每秒几十万条日志、埋点 | RabbitMQ 每个队列基本是单线程处理，消息堆积多了性能明显下降 | Kafka |
| **需要回放历史消息** | 消费确认后消息就删了 | Kafka，或者 RabbitMQ Stream（量小时） |
| **大量消息堆积几小时甚至几天** | RabbitMQ 设计上希望队列「几乎是空的」，堆积上千万条会占满内存和磁盘，拖慢整个节点 | Kafka / RocketMQ |
| **需要「写数据库 + 发消息」强一致** | RabbitMQ 没有事务消息 | RocketMQ 事务消息，或者 Outbox 模式 |
| **只有偶尔几条异步任务** | 部署一个消息中间件不值得 | 数据库任务表 + 定时任务，或已有的 Redis（List / Stream） |

### 一个快速判断（只在 RabbitMQ 和「不用」之间）

```mermaid
flowchart TD
    A[需要异步处理 / 通知其他服务] --> B{每秒消息量}
    B -- 几十条以内 --> C[数据库任务表 / Redis Stream<br/>先别引入新组件]
    B -- 几百到几万条 --> D{需要回放、长时间大量堆积吗？}
    D -- 是 --> E[Kafka / RocketMQ]
    D -- 否 --> F{需要按规则路由、任务队列、<br/>低延迟、简单运维？}
    F -- 是 --> G[RabbitMQ]
    F -- 否 --> H[看团队熟悉哪个<br/>RabbitMQ 和 Kafka 都可以]
    B -- 十万条以上 --> I[Kafka]
```

---

## 4.3.5 完整例子：路由、可靠投递、死信、订单超时

完整代码在 [code/04-tools/rabbitmq](../../code/04-tools/rabbitmq/)，Java（Spring AMQP）和 Python（aio-pika）接口一致。整个消息拓扑：

```
order.fanout  ──(全部)──────────────→ q.sms、q.email
order.direct  ──(invoice)───────────→ q.invoice
              ──(points)────────────→ q.points ──(被拒绝)──→ dlx ──→ q.dead
order.topic   ──(order.paid.*)──────→ q.paid-all
              ──(order.*.cn)────────→ q.cn-all
              ──(order.#)───────────→ q.audit
order.delay   ──(order)─────────────→ q.order-delay（TTL 5 秒，没有消费者）
                                        └─(过期)──→ order.timeout ──→ q.order-timeout ──→ 取消未付订单
```

### 第 1 步：声明交换机、队列和绑定

**Java**（[RabbitConfig.java](../../code/04-tools/rabbitmq/java/src/main/java/com/example/rabbitdemo/RabbitConfig.java)）：把要声明的东西放进 `Declarables`，Spring 启动时自动在 RabbitMQ 里创建。

```java
TopicExchange topic = new TopicExchange(n.topicEx(), true, false);   // durable = true：重启后还在
Queue paidAll = QueueBuilder.durable(n.paidAll()).build();
...
return new Declarables(fanout, direct, topic, sms, email, invoice, paidAll, cnAll, audit,
        BindingBuilder.bind(sms).to(fanout),                              // fanout：不看路由键
        BindingBuilder.bind(invoice).to(direct).with("invoice"),          // direct：完全相等
        BindingBuilder.bind(paidAll).to(topic).with("order.paid.*"),      // topic：* 一个单词
        BindingBuilder.bind(audit).to(topic).with("order.#"));            // topic：# 任意多个单词
```

**Python**（[main.py](../../code/04-tools/rabbitmq/python/app/main.py)）：

```python
topic = await ch.declare_exchange(TOPIC_EX, ExchangeType.TOPIC, durable=True)
q = {name: await ch.declare_queue(name, durable=True) for name in ROUTING_QUEUES}
await q[PAID_ALL].bind(topic, "order.paid.*")
await q[CN_ALL].bind(topic, "order.*.cn")
await q[AUDIT].bind(topic, "order.#")
```

**谁来声明？** 生产者和消费者都可以声明，重复声明同样的定义没有副作用（参数不同会报错）。实践中常见的约定是：**消费者声明自己的队列和绑定**（因为是它想收这些消息），生产者只声明交换机。

### 第 2 步：可靠投递的三板斧

消息从生产者到消费者，要防三个地方丢：

| 环节 | 可能丢的情况 | 对策 |
| --- | --- | --- |
| 生产者 → broker | 网络断了、broker 没收到；路由键写错，消息没进任何队列 | **发布确认**（publisher confirm）+ **mandatory 退回** |
| broker 自己 | broker 重启，内存里的消息没了 | **持久化**：交换机、队列 `durable`，消息 `delivery_mode=2`；生产用仲裁队列 |
| broker → 消费者 | 自动确认模式下，消息一发出去就被删了，消费者处理一半崩溃 | **手动确认**：处理成功才 `ack` |

**发布确认**的代码：

```java
// Java：application.yml 里开启 publisher-confirm-type: correlated 和 publisher-returns: true
CorrelationData cd = new CorrelationData(UUID.randomUUID().toString());
template.convertAndSend(exchange, routingKey, body, m -> {
    m.getMessageProperties().setDeliveryMode(MessageDeliveryMode.PERSISTENT);   // 持久化消息
    return m;
}, cd);
boolean ack = cd.getFuture().get(5, TimeUnit.SECONDS).isAck();   // broker 确认收下了吗？
boolean routed = cd.getReturned() == null;                        // 有没有被退回？
```

```python
# Python：publisher_confirms=True 打开发布确认，on_return_raises=True 让「被退回」变成异常
pub_ch = await conn.channel(publisher_confirms=True, on_return_raises=True)
msg = Message(body.encode(), delivery_mode=DeliveryMode.PERSISTENT)
try:
    await ex.publish(msg, routing_key=routing_key, mandatory=True)   # 等到 broker 确认才返回
except DeliveryError:
    ...  # 没有任何队列能接收这条消息
```

运行 demo 能看到一个很多人没意识到的事实：

```
发到 order.direct   路由键 invoice            broker 确认=True  已进队列
发到 order.direct   路由键 refund             broker 确认=True  没有匹配的队列，被退回！
```

**broker 确认了，不代表消息进了队列**。路由键 `refund` 没有任何队列绑定，broker 收到了、也确认了，但消息无处可去。如果不设 `mandatory`，这条消息会被**悄悄丢掉**。所以两个都要开。

### 第 3 步：消费者手动确认，失败进死信

```java
@RabbitListener(queues = "#{names.points()}", ackMode = "MANUAL")
public void onPoints(Message message, Channel channel) throws IOException {
    long tag = message.getMessageProperties().getDeliveryTag();
    try {
        JsonNode e = json.readTree(message.getBody());
        if (e.path("poison").asBoolean()) throw new IllegalArgumentException("积分规则不存在，无法处理");
        store.points.merge(e.get("userId").asLong(), e.get("amount").asLong(), Long::sum);
        channel.basicAck(tag, false);            // 成功：确认，RabbitMQ 删除这条消息
    } catch (Exception ex) {
        channel.basicNack(tag, false, false);    // 失败：拒绝，requeue=false，不放回队列
    }
}
```

```python
async def on_points(msg: AbstractIncomingMessage) -> None:
    try:
        e = json.loads(msg.body)
        if e.get("poison"):
            raise ValueError("积分规则不存在，无法处理")
        points[e["userId"]] = points.get(e["userId"], 0) + e["amount"]
        await msg.ack()
    except Exception:
        await msg.reject(requeue=False)
```

**为什么 `requeue=false`？** 如果是 `true`，消息被放回队列头部，马上又投递给消费者，又失败，又放回……一条毒消息会让消费者陷入**无限循环**，CPU 打满、日志刷屏。这是 RabbitMQ 最经典的坑。Spring AMQP 在自动确认模式下，监听方法抛异常时**默认就是 requeue=true**，所以本节的 `application.yml` 特意配了 `default-requeue-rejected: false`。

被拒绝的消息去哪了？积分队列声明时指定了**死信交换机**：

```java
Queue points = QueueBuilder.durable(n.points())
        .deadLetterExchange(n.dlx())      // 这个队列里「死掉」的消息，送到 dlx 交换机
        .build();
```

一条消息在三种情况下会变成**死信**：

1. 被消费者拒绝（`nack` / `reject`），并且 `requeue=false`；
2. 在队列里**过期**了（超过 TTL）；
3. 队列满了（超过 `x-max-length`），最老的消息被挤出去。

死信被转发时，RabbitMQ 会在消息头 `x-death` 里记下它从哪个队列来、为什么死。demo 输出：

```
用户 510982 的积分：150（100 + 50，毒消息没有生效）
死信队列收到：来自 java.q.points，原因 rejected，内容 {"userId":510982,"amount":999,"poison":true}
```

### 重试怎么做

上面的代码失败一次就进死信，太绝对了，网络抖一下也进死信不合理。常见的三种重试方式：

| 方式 | 做法 | 优缺点 |
| --- | --- | --- |
| **消费者内存重试** | Spring 配 `spring.rabbitmq.listener.simple.retry.enabled=true`、`max-attempts=3`、`initial-interval=1s`，在消费者里原地重试，耗尽后拒绝进死信 | 最简单。重试期间占着消费者线程 |
| **重试队列** | 失败后发到一个带 TTL 的「重试队列」，过期后死信回原队列，消息头里记重试次数 | 不占线程，可以设较长间隔；拓扑复杂 |
| **仲裁队列的投递上限** | 仲裁队列声明 `x-delivery-limit=3`，消息被 requeue 超过 3 次自动进死信 | RabbitMQ 自带，配置简单。注意 4.0 起仲裁队列默认上限是 20 |

### 第 4 步：延迟队列，订单 30 分钟未付款自动取消

电商最经典的需求：用户下单后 30 分钟不付款，自动取消订单、释放库存。

**RabbitMQ 没有原生的「延迟消息」**，但可以用 **TTL + 死信交换机** 拼出来：

```mermaid
flowchart LR
    P[下单] -->|订单号| DX{{order.delay}}
    DX --> DQ[(q.order-delay<br/>TTL 30 分钟<br/>没有消费者)]
    DQ -->|过期变成死信| TX{{order.timeout}}
    TX --> TQ[(q.order-timeout)]
    TQ --> C[超时检查：<br/>还没付款就取消]
```

关键在于 `q.order-delay` **没有任何消费者**，消息只能在里面「等过期」：

```java
Queue delay = QueueBuilder.durable(n.delayQueue())
        .ttl((int) timeoutMs)                 // 队列里每条消息最多存活这么久
        .deadLetterExchange(n.timeoutEx())    // 过期后转发到这里
        .deadLetterRoutingKey("timeout")
        .build();
```

超时检查的消费者只做一件事：订单如果还是「待支付」，就改成「已取消」。

```python
async def on_order_timeout(msg: AbstractIncomingMessage) -> None:
    async with msg.process():
        order_id = msg.body.decode()
        # 只取消「还没付款」的订单。已经付款的什么都不做，这一步本身就是幂等的
        if orders.get(order_id) == "UNPAID":
            orders[order_id] = "CANCELLED"
```

真实项目里，这一步要写成一条带条件的 SQL：`UPDATE orders SET status='CANCELLED' WHERE id=? AND status='UNPAID'`，影响 1 行才去释放库存。这样就算消息重复投递，或者用户恰好在同一毫秒付款，也不会出错。

demo 输出（演示把 30 分钟缩成了 5 秒）：

```
下了两个订单：O3746901、O3746902，状态都是 UNPAID
2 秒后，O3746902 付款了： PAID
订单 O3746901：CANCELLED（下单后 5007 毫秒被自动取消）
订单 O3746902：PAID（已付款，超时检查什么都没做）
```

**这个方案的局限**：

- **TTL 是整个队列统一的**。想要「有的 30 分钟、有的 15 分钟」，就得建两个队列。
- **不要用「单条消息的 TTL」**（发消息时设置 `expiration`）来做不同的延迟时间。RabbitMQ 只检查**队头**的消息是否过期：队头是一条 30 分钟的消息，后面一条 1 分钟的消息即使早就过期了，也得等前面那条先出去。这叫**队头阻塞**。
- 官方有一个延迟消息插件 `rabbitmq_delayed_message_exchange`，能做任意延迟时间，但它把延迟消息存在单个节点上，不支持高可用，也不适合存大量消息，官方文档明确提示了这些限制。

**延迟消息的几种方案对比**：

| 方案 | 适合 |
| --- | --- |
| RabbitMQ TTL + 死信 | 延迟时间只有固定几档（比如 15 分钟、30 分钟） |
| **RocketMQ 定时消息** | 需要任意延迟时间、量大，**电商超时取消的首选** |
| Redis Sorted Set（分数存到期时间，定时轮询取出到期的） | 已经有 Redis、量不大 |
| 数据库 + 定时任务扫表（`WHERE status='UNPAID' AND created_at < now() - 30 分钟`） | **最朴素、最可靠**，量不大时完全够用，记得给查询条件加索引 |

---

## 4.3.6 RabbitMQ 的高可用与部署形态

| 形态 | 做法 | 适合 |
| --- | --- | --- |
| **单节点** | 一个容器（本节的 docker-compose） | 开发、测试；或者丢了消息影响不大的小系统 |
| **3 节点集群 + 仲裁队列** | 3 台机器组成集群，重要队列声明为 `x-queue-type=quorum`，数据在多数节点上复制，挂 1 台不影响 | **生产环境的标准做法** |
| **跨机房** | Federation（联邦）或 Shovel（铲子）插件，把消息从一个集群搬到另一个集群 | 多地域部署 |
| **云托管** | Amazon MQ for RabbitMQ、CloudAMQP、阿里云消息队列 RabbitMQ 版 | 不想自己运维 |

几个运维要点：

- **集群节点数用奇数**（3 或 5）。仲裁队列需要多数节点存活才能工作，3 台允许挂 1 台，5 台允许挂 2 台。
- **注意：集群不等于队列高可用**。经典队列只存在于创建它的那个节点上，节点挂了队列就不可用。要高可用必须用仲裁队列。
- **监控**：自带的管理网页（端口 15672）能看到每个队列的消息数、消费速度；生产用 `rabbitmq_prometheus` 插件对接 Prometheus + Grafana。要盯的指标：**队列里待消费的消息数**（持续增长说明消费不过来）、**未确认消息数**、**内存和磁盘告警**（触发后 RabbitMQ 会阻塞所有生产者）。
- **`prefetch`（预取数量）要设置**。不设的话，RabbitMQ 会把队列里的消息尽可能多地推给消费者，一个慢消费者可能囤积几万条消息，别的消费者却在闲着。一般设 10 到 300，处理越慢设得越小。

---

## 4.3.7 RocketMQ：为交易而生的消息队列

RocketMQ 由阿里巴巴开发，经历了多年双十一的考验，2016 年捐给 Apache 基金会。它的存储模型和 Kafka 很像（消息按时间保留、按 offset 消费），但在**业务消息**上做了很多 Kafka 没有的功能。国内电商、金融、互联网公司用得很多。

### 核心概念

| 概念 | 说明 | 对应 Kafka 的 |
| --- | --- | --- |
| **NameServer** | 轻量的注册中心，记录「哪个 topic 在哪些 broker 上」。几台 NameServer 之间互不通信，各自独立 | KRaft controller（作用类似，实现简单得多） |
| **Broker** | 存储消息的服务器，分主（Master）和从（Slave） | Broker |
| **Proxy**（5.x 新增） | 无状态的代理层，客户端连 Proxy，便于多语言客户端和云原生部署 | 无 |
| **Topic** | 一类消息 | Topic |
| **MessageQueue（队列）** | Topic 下的分片 | Partition |
| **Tag（标签）** | 消息的二级分类，消费者可以按 tag 过滤，比如 `TagA \|\| TagB` | 无（只能拆 topic） |
| **Producer Group / Consumer Group** | 生产者组、消费者组 | Consumer Group |
| **集群消费 / 广播消费** | 集群消费：组内分摊；广播消费：组内**每个**消费者都收到全部消息 | 只有前者 |

### 功能一：事务消息，解决「写数据库 + 发消息」的一致性

上一节 4.2.7 提过这个难题：

```
写订单（MySQL） + 发「订单已创建」消息（MQ）
→ 写成功、发失败：下游永远不知道这个订单
→ 发成功、写失败（回滚）：下游处理了一个不存在的订单
```

RocketMQ 的**事务消息**用「半消息」解决它：

```mermaid
sequenceDiagram
    participant O as 订单服务
    participant R as RocketMQ
    participant D as 下游（积分服务）
    O->>R: ① 发送半消息（下游暂时看不到）
    R-->>O: ② 半消息存好了
    O->>O: ③ 执行本地事务：写订单表
    alt 本地事务成功
        O->>R: ④ Commit：半消息变成正常消息
        R->>D: ⑤ 投递给下游
    else 本地事务失败
        O->>R: ④ Rollback：删除半消息
    end
    Note over R,O: 如果第 ④ 步因为宕机没发出去
    R->>O: ⑥ 回查：这个事务到底成功了没有？
    O->>O: 查订单表里有没有这条记录
    O-->>R: Commit 或 Rollback
```

关键是第 ⑥ 步**回查**：订单服务在第 ③ 步之后崩溃了，RocketMQ 迟迟收不到 Commit 或 Rollback，就会主动来问「这个事务成没成」。订单服务去查自己的数据库，有这条订单就回答 Commit，没有就回答 Rollback。这样不管在哪一步崩溃，最终状态都是一致的。

用 `rocketmq-spring-boot-starter` 写，大致是这样（示意代码）：

```java
// 发送事务消息
rocketMQTemplate.sendMessageInTransaction("order-topic",
        MessageBuilder.withPayload(orderCreatedEvent).build(), order);

@RocketMQTransactionListener
public class OrderTxListener implements RocketMQLocalTransactionListener {
    // ③ 执行本地事务
    public RocketMQLocalTransactionState executeLocalTransaction(Message msg, Object arg) {
        try {
            orderService.createOrder((Order) arg);      // 写订单表（本地数据库事务）
            return RocketMQLocalTransactionState.COMMIT;
        } catch (Exception e) {
            return RocketMQLocalTransactionState.ROLLBACK;
        }
    }
    // ⑥ 回查：根据数据库里有没有这个订单来回答
    public RocketMQLocalTransactionState checkLocalTransaction(Message msg) {
        String orderId = (String) msg.getHeaders().get("orderId");
        return orderRepo.existsById(orderId) ? RocketMQLocalTransactionState.COMMIT
                                             : RocketMQLocalTransactionState.ROLLBACK;
    }
}
```

**注意事务消息只保证「上游写库」和「消息发出」一致**，下游消费失败不会让上游回滚。下游仍然要靠重试 + 幂等保证最终处理成功。这类「最终一致」的分布式事务方案，第 5 章会和 Seata、Outbox 放在一起比较。

不用 RocketMQ 的话，同样的问题用 **Outbox 模式**解决：订单和「待发消息」写在同一个数据库事务里，再由后台进程或 Debezium 把消息搬到 Kafka / RabbitMQ。两种方案对比：

| | RocketMQ 事务消息 | Outbox 模式 |
| --- | --- | --- |
| 依赖 | 必须用 RocketMQ | 任何 MQ 都行 |
| 业务代码 | 要实现「执行本地事务」和「回查」两个方法 | 多写一张 outbox 表，加一个搬运进程（或 Debezium） |
| 额外延迟 | 低 | 搬运进程轮询会带来一点延迟（用 Debezium 读 binlog 可以很低） |

### 功能二：延迟消息（定时消息）

- **RocketMQ 4.x**：只支持 18 个固定级别：`1s 5s 10s 30s 1m 2m 3m 4m 5m 6m 7m 8m 9m 10m 20m 30m 1h 2h`。订单 30 分钟超时用第 16 级刚好。
- **RocketMQ 5.x**：支持**任意时间**的定时消息（基于时间轮），最长能延迟多久由 broker 的 `timerMaxDelaySec` 配置决定（默认是天级别）。

```java
// 5.x 客户端：30 分钟后投递
Message message = provider.newMessageBuilder()
        .setTopic("order-timeout")
        .setKeys(orderId)
        .setDeliveryTimestamp(System.currentTimeMillis() + Duration.ofMinutes(30).toMillis())
        .setBody(orderId.getBytes(StandardCharsets.UTF_8))
        .build();
producer.send(message);
```

和 RabbitMQ 的 TTL 方案比：每条消息可以有自己的延迟时间，没有队头阻塞，海量延迟消息也扛得住。**电商的订单超时、支付超时、优惠券到期提醒，用 RocketMQ 定时消息最省心**。

### 功能三：顺序消息

和 Kafka 一样，RocketMQ 也只保证**一个队列内**有序。做法也一样：同一个订单的消息发到同一个队列。

```java
// 4.x 风格：按订单号选队列
producer.send(msg, (mqs, m, arg) -> mqs.get(Math.abs(arg.hashCode()) % mqs.size()), orderId);
// 5.x 风格：设置消息组，同组消息严格有序
messageBuilder.setMessageGroup(orderId);
```

消费端要用**顺序消费**模式（4.x 是 `MessageListenerOrderly`，5.x 是把 topic 设为 FIFO 类型）。顺序消费时，一条消息失败会**阻塞**同队列后面的消息，直到它重试成功，这和 Kafka 的阻塞重试是一个道理：要顺序，就得接受「一个卡住，后面都等」。

### 功能四：自动重试和死信

RocketMQ 消费失败后会**自动重试**，普通消息默认最多 16 次，间隔逐渐拉长（10 秒、30 秒、1 分钟、2 分钟……最长 2 小时）。16 次都失败，消息进入名为 `%DLQ%消费者组名` 的**死信队列**。这些在 Kafka 和 RabbitMQ 里都要自己配，RocketMQ 开箱即有。

### RocketMQ 的部署形态

| 形态 | 说明 |
| --- | --- |
| 开发环境 | 1 个 NameServer + 1 个 Broker（5.x 可以把 Proxy 和 Broker 放在一个进程里） |
| 经典生产部署 | 2 个以上 NameServer + 「2 主 2 从」Broker，主从之间同步或异步复制 |
| 高可用自动切换 | 4.x 用 DLedger（基于 Raft）模式；5.x 用 Controller 模式，主节点挂了自动把从节点升为主 |
| 云托管 | 阿里云消息队列 RocketMQ 版、腾讯云 TDMQ RocketMQ 版 |

RocketMQ 的 Broker 默认要求的内存不小（官方 Docker 镜像默认堆就是几个 GB），这也是本节代码只用 RabbitMQ 演示的原因：让读者「一条命令、几百 MB 内存」就能跑起来。

### 什么时候选 RocketMQ

- **电商、金融的核心交易链路**，要事务消息、定时消息、顺序消息、消费重试，而且消息量大（RabbitMQ 扛不住堆积）。
- **团队以 Java 为主**，而且在国内（中文资料、云服务都多）。
- 反过来：**Python、Go、Node 为主的团队**要慎重，客户端成熟度不如 Kafka 和 RabbitMQ；**做日志、埋点、大数据管道**，Kafka 的生态（Flink、Connect、Debezium）优势太明显。

---

## 4.3.8 五个消息系统怎么选

### 总对比

| | Kafka | RabbitMQ | RocketMQ | Pulsar | Redis Stream |
| --- | --- | --- | --- | --- | --- |
| 吞吐 | ★★★★★ | ★★★ | ★★★★ | ★★★★★ | ★★★（受内存限制） |
| 延迟 | ★★★★ | ★★★★★ | ★★★★ | ★★★★ | ★★★★★ |
| 灵活路由 | ★ | ★★★★★ | ★★★ | ★★★ | ★ |
| 回放 / 堆积 | ★★★★★ | ★★ | ★★★★ | ★★★★★ | ★★ |
| 事务消息 | ★★（只在 Kafka 内部） | ✗ | ★★★★★ | ★★★ | ✗ |
| 延迟消息 | ✗ | ★★（TTL 拼凑 / 插件） | ★★★★★ | ★★★★ | ✗ |
| 消费重试 + 死信 | 自己实现 | 死信交换机 | 内置 | 内置 | 自己实现 |
| 运维难度 | 中 | 低 | 中 | 高（还要 BookKeeper） | 极低 |
| 生态 | 最强 | 强 | 国内强 | 增长中 | 一般 |

### 按场景选

| 场景 | 首选 | 理由 |
| --- | --- | --- |
| 日志收集、用户行为埋点 | **Kafka** | 量大、要进大数据平台 |
| 数据库变更同步（CDC）到 ES / 缓存 / 数仓 | **Kafka** + Debezium | Debezium 是 Kafka Connect 插件 |
| 实时计算（大屏、风控特征） | **Kafka** + Flink | 标准组合 |
| 订单创建后通知积分、短信、仓库 | Kafka / RabbitMQ / RocketMQ 都行 | 看团队熟悉哪个、公司已经有哪个 |
| 下单写库和发消息必须一致 | **RocketMQ** 事务消息，或任意 MQ + Outbox | |
| 订单 30 分钟超时取消 | **RocketMQ** 定时消息；量小用数据库扫表 | |
| 后台任务队列（导出、发邮件、转码） | **RabbitMQ**；Python 项目常用 Celery（底层就是 RabbitMQ 或 Redis） | 竞争消费者 + prefetch |
| 复杂的消息路由（按地区、类型、级别订阅） | **RabbitMQ** | topic 交换机 |
| 小项目、几十条每秒、已有 Redis | **Redis Stream** 或数据库任务表 | 不新增组件 |
| 多租户、跨地域复制、超大规模 | **Pulsar** | 计算存储分离，扩容不用搬数据 |

### 一张决策树

```mermaid
flowchart TD
    A[要选一个消息系统] --> B{量很小？<br/>每秒几十条、已有 Redis 或数据库}
    B -- 是 --> C[Redis Stream / 数据库任务表]
    B -- 否 --> D{主要用途是日志、埋点、<br/>CDC、流计算、需要回放？}
    D -- 是 --> E[Kafka]
    D -- 否 --> F{需要事务消息或<br/>海量任意时间的延迟消息？}
    F -- 是 --> G[RocketMQ<br/>团队以 Java 为主时]
    F -- 否 --> H{需要复杂路由、任务队列、<br/>低延迟、运维简单？}
    H -- 是 --> I[RabbitMQ]
    H -- 否 --> J[选团队最熟悉的那个<br/>公司已有的优先]
```

**最后一条建议**：一个公司里消息系统**不要超过两种**。常见的组合是「Kafka 管数据管道 + RabbitMQ 或 RocketMQ 管业务消息」。每多一种，就多一套运维、监控、客户端封装和踩坑经验。

---

## 4.3.9 常见的坑

| 坑 | 表现 | 怎么避免 |
| --- | --- | --- |
| **消费失败 requeue=true** | 一条毒消息被无限重投，CPU 100%，日志刷屏 | 失败时 `requeue=false` 进死信；Spring 配 `default-requeue-rejected: false`；或用仲裁队列的投递次数上限 |
| **只开了发布确认，没开 mandatory** | 路由键写错，broker 确认了，消息却被悄悄丢掉 | 同时开启 `mandatory` 和退回回调 |
| **队列和消息没有持久化** | RabbitMQ 重启后消息全没了 | 交换机、队列 `durable`，消息 `PERSISTENT`；生产用仲裁队列 |
| **自动确认模式** | 消息一推给消费者就被删除，消费者处理一半崩溃，消息丢了 | 手动确认，处理成功再 ack |
| **不设 prefetch** | 一个消费者囤了几万条未确认消息，其他消费者闲着；重启时这些消息全部重投 | `prefetch` 设 10 到 300 |
| **每发一条消息就新建一个连接** | 连接数爆炸，RabbitMQ 内存飙升 | 复用连接，按线程用通道；Spring 的 `CachingConnectionFactory` 已经帮你做了 |
| **把 RabbitMQ 当数据库存大量消息** | 堆积几千万条，节点内存告警，阻塞所有生产者 | 消费速度要跟上；需要堆积就用 Kafka / RocketMQ；设 `x-max-length` 兜底 |
| **用单条消息 TTL 做不同的延迟** | 短延迟的消息被长延迟的消息挡住，迟迟不投递 | 按延迟档位建多个队列；或用 RocketMQ 定时消息 |
| **以为 RocketMQ 事务消息能保证下游成功** | 下游消费失败，上游订单已经提交，数据不一致 | 事务消息只管上游；下游要重试 + 幂等，必要时做对账 |
| **顺序消息里一条失败卡住整个队列** | 某个订单的消息一直失败，同队列其他订单都被堵住 | 失败多次后人工介入；设计上让失败尽量可恢复 |
| **集群部署了，但队列还是经典队列** | 节点挂了，上面的队列不可用 | 重要队列用 `x-queue-type=quorum` |

---

## 4.3.10 总结：检查清单

**选型时问自己**：

- [ ] 真的需要消息队列吗？量是多少？数据库任务表、Redis Stream 是不是就够了？
- [ ] 需要回放、大量堆积吗？（是 → Kafka / RocketMQ）
- [ ] 需要复杂路由、任务队列、极低延迟吗？（是 → RabbitMQ）
- [ ] 需要事务消息、任意时间延迟消息吗？（是 → RocketMQ）
- [ ] 公司已经在用哪个？团队熟悉哪个？主要用什么语言？
- [ ] 自建还是用云托管？

**用 RabbitMQ 时检查**：

- [ ] 交换机、队列 `durable`，消息持久化
- [ ] 生产者开了发布确认 + `mandatory`，并处理了确认失败和退回
- [ ] 消费者手动确认，失败 `requeue=false`
- [ ] 每个业务队列都配了死信交换机，死信队列有告警
- [ ] 设置了 `prefetch`
- [ ] 消费者是幂等的（重复投递一定会发生）
- [ ] 生产环境是 3 节点集群 + 仲裁队列
- [ ] 监控了队列积压、未确认数、内存和磁盘告警

**用 RocketMQ 时检查**：

- [ ] 事务消息实现了回查方法，回查逻辑基于数据库的真实状态
- [ ] 顺序消息用订单号之类的业务 key 选队列，消费端用顺序模式
- [ ] 消费者幂等，死信队列 `%DLQ%组名` 有人处理
- [ ] 至少 2 主 2 从，或者开启自动主从切换

---

## 动手练习

1. **跑起来**：`docker compose up --build`，运行 `python scripts/demo.py`，然后打开 http://localhost:15672 ，在 Exchanges 页面点进 `py.order.topic`，看它的绑定列表。
2. **自己加一条路由**：新建一个队列 `q.us-paid`，只接收「美国区的支付事件」。绑定键该怎么写？Java 和 Python 各改一份，再跑一次 demo 验证。
3. **复现无限重投**：把 `on_points` 里的 `reject(requeue=False)` 改成 `requeue=True`，发一条毒消息，观察日志和管理网页上的消息速率。改回来之后思考：为什么这个坑这么常见？
4. **加上重试**：Java 版在 `application.yml` 里开启 `spring.rabbitmq.listener.simple.retry`（最多 3 次，间隔 1 秒），把积分监听器改回自动确认模式，验证毒消息先重试 3 次再进死信。
5. **两档超时**：普通订单 30 分钟超时，秒杀订单 5 分钟超时。用 TTL + 死信的方案，你需要几个队列？画出拓扑图。
6. **思考题**：一个在线教育平台，要做三件事：(a) 用户购买课程后开通权限、发邮件、给推荐人返佣金；(b) 记录用户看视频的每一次暂停、拖动、倍速，每天几亿条；(c) 直播课开始前 10 分钟提醒报名的学生。分别选什么消息系统？如果只允许选两种呢？

<details>
<summary>练习 2 参考答案</summary>

绑定键写 `order.paid.us`（完全匹配也可以写在 topic 交换机上），或者 `order.paid.us.#`（如果以后路由键可能再加一级，比如 `order.paid.us.vip`）。不能写 `*.paid.us`，因为那样 `refund.paid.us` 这种不相关的路由键也会匹配进来（虽然现在没有，但规则要写得精确）。

</details>

<details>
<summary>练习 5 参考答案</summary>

需要两个延迟队列：`q.order-delay-30m`（TTL 30 分钟）和 `q.order-delay-5m`（TTL 5 分钟），它们的死信交换机都指向同一个 `order.timeout`，最后进同一个 `q.order-timeout` 由同一个消费者处理。下单时根据订单类型选择发到哪个延迟队列（可以用 direct 交换机，路由键 `normal` / `seckill`）。

如果延迟档位越来越多（10 种以上），说明 TTL 方案已经不合适了，应该换 RocketMQ 定时消息或 Redis Sorted Set。

</details>

<details>
<summary>练习 6 参考思路</summary>

- (a) 购买后的多个下游：业务消息，量不大，但「开通权限」和「订单入库」要一致。可以用 **RocketMQ 事务消息**，或者 **RabbitMQ / Kafka + Outbox**。返佣金涉及钱，下游必须幂等。
- (b) 每天几亿条播放行为：典型的埋点数据，量大、要进数据仓库做分析，**Kafka**。
- (c) 直播开始前 10 分钟提醒：延迟消息。直播时间是任意的（可能提前几天报名），用 **RocketMQ 定时消息**；如果没有 RocketMQ，用**数据库 + 定时任务**每分钟扫一次「10 分钟后开始的直播」，量很小，非常可靠。
- **只允许两种**：Kafka（管埋点）+ RocketMQ（管业务消息、事务消息、定时消息）。如果团队不熟 Java，换成 Kafka + RabbitMQ，(a) 用 Outbox，(c) 用数据库定时任务。

</details>

---

**上一节**：[4.2 Kafka：高吞吐的事件流平台](./02-kafka.md) ｜ **下一节**：[4.4 MySQL 与 PostgreSQL：关系型数据库的选择](./04-mysql-postgresql.md)
