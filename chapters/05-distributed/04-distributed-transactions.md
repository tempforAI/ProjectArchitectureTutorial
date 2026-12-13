# 5.4 分布式事务：2PC、TCC、Saga、本地消息表、事务消息

> 📺 配套视频：[videos/ch05-04-distributed-transactions.mp4](../../videos/ch05-04-distributed-transactions.mp4) ｜ 💻 代码：[code/05-distributed/distributed-tx](../../code/05-distributed/distributed-tx/)

学完这一节，你应该能回答：

1. 单体里一个 `@Transactional` 就搞定的事，拆成微服务以后为什么就不行了？
2. 两阶段提交（2PC）是怎么工作的？为什么互联网公司很少用？
3. TCC 的 Try、Confirm、Cancel 各干什么？「空回滚」「悬挂」是什么，怎么防？
4. Saga 和 TCC 有什么区别？补偿为什么不等于回滚？
5. 本地消息表和 RocketMQ 事务消息解决的是什么问题？为什么它们是互联网最常用的方案？
6. Seata 的 AT、TCC、Saga、XA 四种模式分别对应什么？
7. 拿到一个跨服务的业务，**到底该选哪一种**？

> 这一节建立在前两节之上：5.1 说清了为什么分布式系统里常常只能要「最终一致」，5.3 讲了幂等。你会发现，**这一节的每一种方案都要求参与方幂等**，否则重试和补偿本身就会制造新的错误。

---

## 5.4.1 问题是怎么出现的

### 单体的时候

还是那个电商系统。用户下单，要做四件事：

1. 创建订单；
2. 扣库存；
3. 扣余额（或者冻结支付金额）；
4. 给用户加积分。

在单体应用里，四张表在同一个 MySQL 里，代码大概是这样：

```java
@Transactional
public void placeOrder(OrderRequest req) {
    orderMapper.insert(...);
    stockMapper.deduct(...);
    accountMapper.deduct(...);
    pointsMapper.add(...);
}
```

任何一步抛异常，数据库把前面做的全部回滚。**要么全做，要么全不做**，这就是事务的原子性。你几乎不用操心。

### 拆成微服务以后

第 2 章讲过，业务大了以后会拆服务：订单服务、库存服务、账户服务、积分服务，**每个服务有自己的数据库**。

现在 `placeOrder` 变成了：

```java
@Transactional          // 只管得了订单库
public void placeOrder(OrderRequest req) {
    orderMapper.insert(...);               // 订单库，本地
    inventoryClient.deduct(...);           // HTTP 调库存服务，它自己提交了
    accountClient.deduct(...);             // HTTP 调账户服务，它自己提交了
    pointsClient.add(...);                 // HTTP 调积分服务
}
```

`@Transactional` 只能管住订单库。库存服务、账户服务在**它们自己的库里**提交了，订单服务的事务回滚时，它们根本不知道。

出事的方式有很多种：

```mermaid
sequenceDiagram
    autonumber
    participant O as 订单服务
    participant S as 库存服务
    participant A as 账户服务
    participant P as 积分服务
    O->>O: 插入订单（本地事务还没提交）
    O->>S: 扣库存
    S-->>O: 成功（库存库已提交）
    O->>A: 扣余额
    A-->>O: 成功（账户库已提交）
    O->>P: 加积分
    P--xO: 超时
    Note over O: 抛异常，订单回滚
    Note over S,A: 库存扣了，钱扣了，订单却没了
```

更糟的是第 13 步的「超时」：积分到底加没加？不知道（5.3 讲过，超时不等于失败）。

这就是**分布式事务**要解决的问题：**一个业务操作跨了多个数据库（或者多个服务），怎么让它们要么都成功，要么都失败（或者最终都回到一致的状态）**。

### 还有一个更常见、更隐蔽的版本

就算只有一个数据库，只要你**同时写数据库和发消息**，也是分布式事务：

```java
@Transactional
public void placeOrder(OrderRequest req) {
    orderMapper.insert(...);
    kafkaTemplate.send("order-created", ...);   // 消息队列是另一个系统
}
```

- 消息发出去了，然后数据库提交失败：下游收到一个「不存在的订单」。
- 数据库提交了，消息发送失败（Kafka 抖了一下，或者进程刚好被 kill）：下游永远不知道有这个订单，积分永远不加。

这个问题叫**双写问题**（dual write）。它比「跨四个服务」更常见，因为几乎每个用了消息队列的系统都会碰到。配套代码的第一个演示就是它：

```
1) 反面教材：先提交订单，再直接发消息。发消息时 Kafka 刚好出错
   HTTP 500：订单 1 已提交，但消息发送失败：积分永远不会加了
   订单 1 个｜消息：待投递 0，已投递 0｜积分合计 0｜跳过的重复消息 0
   ← 订单在，积分永远是 0：两边对不上了
```

---

## 5.4.2 打个比方：连锁店办一场婚宴

你的连锁餐厅接了一场婚宴，要同时搞定三件事：**订宴会厅**（自己的店）、**订鲜花**（隔壁花店）、**订婚礼蛋糕**（合作的蛋糕店）。三家是三个老板、三本账，谁也管不了谁。

客户的要求是：三样要么都订上，要么都别订。只订了蛋糕没订到宴会厅，蛋糕钱就白花了。

有几种办法：

| 办法 | 怎么做 | 对应方案 |
| --- | --- | --- |
| **婚礼策划人统一指挥** | 策划人先挨个问：「那天你们能接吗？能的话先给我留着，别接别人的单。」三家都说能，策划人一声令下：「都确认！」有一家说不能，策划人说：「都别留了。」 | **两阶段提交（2PC）** |
| **先预留，再确认或取消** | 三家各自先「预留」：宴会厅先锁档期，花店先把花挪到一边，蛋糕店先收定金。都预留成功了，再挨个确认；有一家失败，就挨个取消预留。 | **TCC** |
| **直接下单，出事了挨个撤** | 先订宴会厅，再订花，再订蛋糕。蛋糕店说做不了，就反过来打电话：退花、退宴会厅。退的时候可能还要赔点违约金。 | **Saga** |
| **自己记账，慢慢通知** | 宴会厅订好的同时，在自己账本上记一笔「待通知花店、蛋糕店」。店员每隔一会儿翻账本，打电话通知，打不通就过会儿再打，直到对方说「收到了」。 | **本地消息表 / 事务消息** |

这个比喻里有几个关键点，后面会反复用到：

- **策划人方案**最「强一致」，但策划人一失联，三家都干等着，不敢接别的单。
- **预留方案**要求每家店都**支持「预留」这个动作**，改造成本高。
- **挨个撤方案**简单，但**撤销不等于没发生过**：花店已经把花包好了，退的时候花店知道这件事发生过，可能还要收费。
- **记账通知方案**最省事，但前提是**后面的事一定能成功**（花店不会拒绝，只是可能暂时联系不上）。

---

## 5.4.3 先放下一个执念：你不一定需要「强一致」

在讲具体方案之前，先说一个最重要的观点：

> **能不用分布式事务，就别用。用的话，优先选最终一致的方案。**

为什么？回忆 5.1：在会发生网络分区的系统里，**强一致和高可用不能兼得**。所有能做到「跨服务强一致」的方案（2PC、XA），都要在过程中**锁住资源、等待协调者**，任何一个参与者慢了、挂了，整个事务就卡住。在高并发的互联网业务里，这个代价通常付不起。

而大多数业务**其实能接受短暂的不一致**：

- 下单后积分晚 1 秒到账，用户不会发现。
- 支付成功后，物流单晚几秒创建，没关系。
- 退款后，优惠券晚几秒退回，也没关系。

真正需要「同时成功同时失败」的，往往只有一小部分，比如**扣库存和创建订单**（不然会超卖或者有单没货），**转账的两边**（不然钱凭空多了或少了）。

所以在动手之前，先问自己三个问题：

1. **能不能不跨服务？** 如果两件事必须原子，可能说明服务拆得不对。比如「订单」和「订单明细」拆成两个服务，就是给自己找麻烦（第 2 章讲过服务边界怎么划）。
2. **能不能接受最终一致？** 能的话，本地消息表、事务消息几乎是免费的午餐。
3. **不一致了能不能发现、能不能修？** 有对账、有补偿任务，很多问题就从「事故」变成了「延迟」。

带着这个心态，再来看各种方案。我们按「从强一致到最终一致」的顺序讲。

---

## 5.4.4 两阶段提交（2PC / XA）

### 怎么工作

2PC 引入一个**协调者**（Coordinator，就是婚礼策划人），各个数据库是**参与者**（Participant）。

```mermaid
sequenceDiagram
    autonumber
    participant C as 协调者
    participant O as 订单库
    participant S as 库存库
    Note over C,S: 第一阶段：准备（Prepare）
    C->>O: 准备好了吗？
    O->>O: 执行 SQL，写 redo/undo 日志，不提交，锁住行
    O-->>C: 可以（投赞成票）
    C->>S: 准备好了吗？
    S->>S: 执行 SQL，不提交，锁住行
    S-->>C: 可以
    Note over C,S: 第二阶段：提交（Commit）
    C->>O: 提交
    O-->>C: 完成，释放锁
    C->>S: 提交
    S-->>C: 完成，释放锁
```

如果第一阶段有任何一个参与者投了反对票（或者超时），第二阶段就改成全部**回滚**。

数据库对 2PC 的标准支持叫 **XA 协议**。MySQL（InnoDB）支持 XA：

```sql
XA START 'xid-1';
UPDATE stock SET available = available - 1 WHERE sku_id = 88;
XA END 'xid-1';
XA PREPARE 'xid-1';       -- 第一阶段：准备
XA COMMIT 'xid-1';        -- 第二阶段：提交（或者 XA ROLLBACK 'xid-1'）
```

Java 里有 JTA 规范和实现（Atomikos、Narayana），可以让一个 `@Transactional` 同时管多个数据源。阿里开源的 **Seata** 也提供了 **XA 模式**。

### 2PC 的问题

配套代码 `skeletons/TwoPhaseCommitDemo.java`（`two_pc_demo.py`）把这几个问题演示了出来：

```
3) 协调者在第一阶段之后宕机：参与者卡住
   第一阶段：问所有参与者能不能提交
   [订单库] 准备 xa-3：已经做完但没提交，锁住资源，投赞成票
   [库存库] 准备 xa-3：已经做完但没提交，锁住资源，投赞成票
   协调者在发出决定之前宕机了！
   [订单库] 状态 PREPARED，锁还没释放：不知道该提交还是回滚，只能等协调者恢复
   [库存库] 状态 PREPARED，锁还没释放：不知道该提交还是回滚，只能等协调者恢复
   ← 这就是 2PC 的同步阻塞：被锁住的行，其他事务都得排队等
```

1. **同步阻塞，锁的时间长**：从第一阶段开始锁行，到第二阶段结束才释放，中间要等**所有参与者**和网络往返。热门商品的库存行被锁住，其他下单请求全部排队。并发一高，吞吐量断崖式下降。
2. **协调者单点**：协调者在两个阶段之间挂了，参与者投了赞成票，既不敢提交也不敢回滚，只能干等（这正是 5.1 讲的：选了 C，就要牺牲 A）。
3. **第二阶段也可能不一致**：协调者发出提交命令，订单库收到了，库存库因为网络没收到。订单库提交了，库存库还在等。直到协调者恢复、重发，才能一致。
4. **要求所有参与者都支持 XA**：Redis、Kafka、Elasticsearch、第三方支付接口都不支持。你没法让「扣库存」和「调支付宝」一起 XA。

> 还有个**三阶段提交（3PC）**，在 2PC 前面加了一个「询问」阶段，并给参与者加了超时自动提交。它缓解了阻塞，但在网络分区时会导致不一致，工程上几乎没人用。了解名字就够了。

### 什么时候用

- **参与者都是关系型数据库**，而且数量少（两三个）；
- **并发不高**，比如后台管理系统、内部财务系统；
- **强一致是硬要求**，而且业务上没法设计补偿。

互联网高并发的主链路（下单、支付）**基本不用**。

---

## 5.4.5 Seata AT 模式：自动生成补偿的「2PC」

Seata（阿里开源，原名 Fescar）是国内最常用的分布式事务框架，它提供四种模式：**AT、TCC、Saga、XA**。XA 就是上面讲的 2PC，TCC 和 Saga 后面讲，这里先说它的招牌：**AT 模式**。

### 思路

AT 模式想做到：**你像写本地事务一样写代码，框架帮你搞定分布式事务**。

```java
@GlobalTransactional          // Seata 的注解，开启一个全局事务
public void placeOrder(OrderRequest req) {
    orderMapper.insert(...);
    inventoryClient.deduct(...);   // 库存服务里正常写 SQL
    accountClient.deduct(...);
}
```

它的原理：

1. **第一阶段**：每个服务执行 SQL 时，Seata 的数据源代理会**解析 SQL**，记下修改前的数据（before image）和修改后的数据（after image），写进各自库里的 `undo_log` 表。业务 SQL 和 `undo_log` 在**同一个本地事务**里提交，**马上释放数据库锁**。
2. **第二阶段**：
   - 全局提交：异步删掉 `undo_log` 就行，很快。
   - 全局回滚：根据 `undo_log` **自动生成反向 SQL**（比如 `available - 1` 的反向就是把值改回 before image），执行回滚。

和 2PC 比，它的数据库锁在第一阶段就释放了，所以**吞吐量好很多**。

### 代价

- **全局锁**：为了防止别的全局事务在回滚前改了同一行（脏写），Seata 在 TC（事务协调器，一个独立部署的服务）上维护「全局锁」。同一行数据的全局事务还是要排队。
- **隔离性默认是「读未提交」**：第一阶段提交后，别的事务能读到还没全局提交的数据。需要的话要用 `SELECT ... FOR UPDATE` 配合全局锁。
- **要部署和运维 Seata Server（TC）**，它本身要高可用。
- **只支持关系型数据库**，而且对 SQL 有限制（复杂 SQL 解析不了）。
- 回滚时如果数据已经被别人改了（after image 对不上），需要人工处理。

### 什么时候用

已经用了 Spring Cloud Alibaba、参与方都是 MySQL、并发中等、团队希望**业务代码少改动**。它是「快速上手」的选择，但别把它当成银弹。

---

## 5.4.6 TCC：把「预留」做进业务里

### 思路

TCC 是 Try、Confirm、Cancel 三个单词的首字母。它要求每个参与的服务提供**三个接口**：

| 阶段 | 做什么 | 例子：扣余额 |
| --- | --- | --- |
| **Try** | 检查 + **预留资源** | 检查余额够不够，够的话把 100 元从「可用余额」挪到「冻结金额」 |
| **Confirm** | 真正使用预留的资源 | 把冻结的 100 元扣掉 |
| **Cancel** | 释放预留的资源 | 把冻结的 100 元挪回可用余额 |

流程和 2PC 很像：所有参与者 Try 都成功，就全部 Confirm；任何一个 Try 失败，就全部 Cancel。

```mermaid
sequenceDiagram
    autonumber
    participant TM as 事务协调者
    participant A as 余额账户
    participant B as 购物金账户
    TM->>A: Try：冻结 80
    A-->>TM: 成功
    TM->>B: Try：冻结 20
    B-->>TM: 成功
    TM->>A: Confirm：扣掉冻结的 80
    TM->>B: Confirm：扣掉冻结的 20
    Note over TM,B: 任何一个 Try 失败，就对所有参与者调 Cancel
```

和 2PC 的关键区别：**2PC 的「预留」是数据库帮你锁行，TCC 的「预留」是业务自己设计的**（冻结字段、预占库存）。Try 做完就提交本地事务、释放数据库锁，其他请求可以继续操作没被冻结的那部分余额。所以 TCC 并发性能好得多。

### 表结构怎么改

TCC 要在业务表里加「预留」的字段：

```sql
-- 账户表：加一个冻结金额
ALTER TABLE account ADD COLUMN frozen DECIMAL(12, 2) NOT NULL DEFAULT 0;

-- 库存表：加一个预占数量
ALTER TABLE stock ADD COLUMN reserved INT NOT NULL DEFAULT 0;

-- TCC 事务记录表：每个参与方一张，防空回滚、防悬挂、保证幂等
CREATE TABLE tcc_tx_record (
    xid        VARCHAR(64) PRIMARY KEY,     -- 全局事务号
    state      VARCHAR(16) NOT NULL,        -- TRIED / CONFIRMED / CANCELLED
    amount     DECIMAL(12, 2) NOT NULL,
    updated_at TIMESTAMP NOT NULL
);
```

### TCC 的三个坑：幂等、空回滚、悬挂

这是 TCC 面试必问、实现必踩的三个坑。都是**网络不可靠**造成的。

**1. 幂等**：Confirm、Cancel 失败了，协调者会**一直重试**（因为它们必须成功）。所以 Confirm、Cancel 都必须幂等：已经 Confirm 过的，再来一次直接返回成功。

**2. 空回滚**：Try 的请求丢了（或者超时），参与者根本没执行 Try。协调者认为失败，发来 Cancel。参与者一查：没有冻结记录，冻结了个寂寞，回滚什么？**此时要正常返回成功**，同时**记一笔「已取消」**。

**3. 悬挂**：更绝的情况。Try 的请求在网络里堵了很久，协调者超时后发了 Cancel（空回滚），**之后**那个堵住的 Try 才到达参与者。如果参与者照常执行 Try，就会冻结一笔钱，而这个全局事务已经结束了，**再也不会有人来 Confirm 或 Cancel**，这笔钱就永远冻住了，这叫「悬挂」。防法：Try 执行前先查事务记录，看到「已取消」就拒绝执行。

```mermaid
sequenceDiagram
    autonumber
    participant TM as 协调者
    participant A as 余额账户
    TM-)A: Try：冻结 60（请求在网络里堵住了）
    Note over TM: 等了 3 秒，超时，决定回滚
    TM->>A: Cancel
    A->>A: 没有 Try 记录：空回滚，记下 CANCELLED
    A-->>TM: 成功
    Note over A: 过了一会儿，堵住的 Try 到了
    A->>A: 查到 CANCELLED：拒绝执行（防悬挂）
```

配套的 `skeletons/TccDemo.java`（`tcc_demo.py`）把三种情况都演示了：

```
3) Confirm 被重复调用（协调者没收到应答，又发了一次）
   [余额账户] Confirm tx-1：状态是 CONFIRMED，直接返回（幂等）

4) 空回滚 + 防悬挂：Try 的请求堵在网络里，协调者超时后先发了 Cancel
   [余额账户] Cancel tx-3：没有 Try 记录，空回滚，记下 CANCELLED
   [余额账户] Try  tx-3：已经回滚过了，拒绝执行（防悬挂）
```

核心代码就是一张事务记录表，三个方法都先查它：

```java
boolean tryFreeze(String xid, int amount) {
    TxRecord r = tx.get(xid);
    if (r != null && r.state().equals("CANCELLED")) return false;  // 防悬挂
    if (r != null) return true;                                    // 幂等
    if (balance < amount) return false;
    balance -= amount;
    frozen += amount;
    tx.put(xid, new TxRecord("TRIED", amount));
    return true;
}

void cancel(String xid) {
    TxRecord r = tx.get(xid);
    if (r == null) { tx.put(xid, new TxRecord("CANCELLED", 0)); return; }  // 空回滚
    if (!r.state().equals("TRIED")) return;                                 // 幂等
    balance += r.amount();
    frozen -= r.amount();
    tx.put(xid, new TxRecord("CANCELLED", r.amount()));
}
```

真实代码里，「查记录 + 改余额 + 写记录」要放在**同一个本地事务**里，事务记录表的 `xid` 做主键，并发时靠主键冲突兜底。

### 用框架

- **Seata TCC 模式**：在接口上加 `@TwoPhaseBusinessAction(name = "deduct", commitMethod = "confirm", rollbackMethod = "cancel")`，Seata 负责协调和重试。Seata 1.5 以后提供了 `useTCCFence = true`，自动帮你处理幂等、空回滚和悬挂（原理就是上面那张事务记录表）。
- 也有团队自研轻量的 TCC 协调器。

### 代价

- **代码量翻三倍**：每个业务操作都要写 Try、Confirm、Cancel 三个方法，还要改表结构。
- **业务侵入大**：要和业务方一起设计「预留」是什么。有些操作很难预留，比如「发短信」「调第三方扣款」（你没法让支付宝先冻结再确认）。
- 坑多：幂等、空回滚、悬挂，每一个都要写对、测到。

### 什么时候用

- 对一致性要求高、对**并发性能**也有要求，比如**扣库存、扣余额、扣积分**这种「资源类」操作；
- 参与方都是自己团队的服务，能改；
- 业务能设计出「预留」。

---

## 5.4.7 Saga：一步一步做，出事倒着撤

### 思路

Saga 来自 1987 年的一篇数据库论文，思路非常朴素：

1. 把一个长事务拆成一串**本地事务** T1、T2、T3……，每一步**直接提交**；
2. 每一步都配一个**补偿操作** C1、C2、C3……；
3. 某一步 Ti 失败了，就**倒着执行**前面每一步的补偿：Ci-1、……、C2、C1。

```mermaid
sequenceDiagram
    autonumber
    participant SO as Saga 编排器（订单服务）
    participant O as 订单库
    participant S as 库存服务
    participant A as 账户服务
    participant L as 物流服务
    SO->>O: T1 创建订单（待确认）
    SO->>S: T2 扣库存
    SO->>A: T3 扣款
    SO->>L: T4 创建运单
    L--xSO: 失败：地址不在配送范围
    Note over SO: 倒着补偿
    SO->>L: C4 取消运单（空补偿）
    SO->>A: C3 退款
    SO->>S: C2 回补库存
    SO->>O: C1 取消订单
```

和 TCC 比：**Saga 没有「预留」这一步，每一步都是真刀真枪地做了**。所以 Saga 的参与方不需要改表结构，只需要多提供一个「撤销」接口。退款、回补库存、取消订单，这些接口很多系统本来就有。

### 补偿不等于回滚

这是 Saga 最需要理解的一点。数据库回滚是「当作什么都没发生」，而补偿是**用一个新的业务操作把影响抵消掉**，叫**语义补偿**：

- 扣了 100 元，补偿是「退款 100 元」，账户流水里有一笔扣款和一笔退款，**两条记录都在**。
- 发了一封「下单成功」邮件，补偿只能是再发一封「订单已取消」，第一封收不回来。
- 扣款后用户已经用余额买了别的东西，退款时余额够不够？要考虑。

所以设计 Saga 时，要给每一步都问一句：**它的补偿是什么？补偿一定能成功吗？** 补偿不能成功的操作（比如发短信、调用不可撤销的第三方接口），要**放到最后一步**，前面都成功了再做。

### 隔离性：别人能看到中间状态

Saga 每一步都直接提交，所以**在整个 Saga 结束之前，别人能看到中间状态**。比如库存已经扣了，订单还没确认，这时另一个用户来买，看到库存少了一个。如果最后补偿了，库存又加回来。

这在大多数业务里能接受，但要注意：

- **用业务状态标记中间态**：订单先是 `PENDING`（待确认），全部成功才变 `CONFIRMED`。前端看到 `PENDING` 显示「处理中」，其他业务看到 `PENDING` 的订单不发货。
- **先做「可以补偿」的，后做「补偿代价大」的**：先扣库存（补偿容易），再扣款（补偿要走退款流程），最后发通知（补偿不了）。

### 两种组织方式：编排和协同

| | 编排式（Orchestration） | 协同式（Choreography） |
| --- | --- | --- |
| 怎么做 | 有一个**中心编排器**，按顺序调用每个服务，失败时负责补偿 | 没有中心，每个服务做完自己的事**发一个事件**，下一个服务监听事件接着做；失败时发失败事件，前面的服务监听后自己补偿 |
| 比喻 | 婚礼策划人挨个打电话 | 宴会厅订好了在群里说一声，花店看到了去订花，花店订好了在群里说一声…… |
| 优点 | 流程集中在一个地方，好理解、好调试、好加步骤 | 服务之间解耦，没有中心节点 |
| 缺点 | 编排器本身要高可用，要持久化 Saga 状态 | 流程散落在各个服务里，步骤一多就没人说得清整个流程；容易出现循环依赖 |
| 适合 | 步骤多、流程复杂、需要看清每一步状态 | 两三步的简单流程 |

**推荐默认用编排式**。配套代码就是编排式。

### 编排器要做好的几件事

配套代码 `SagaOrchestrator.java` / `saga.py` 演示了这几条规矩：

**1. 每一步、每个补偿都要幂等**：编排器重试时，同一个请求可能到达两次。用 `saga_id` 当幂等键，写流水表（5.3 的「流水表 + 唯一索引」）：

```python
def deduct_stock(c: Ctx) -> str:
    inventory_db.execute("BEGIN")
    try:
        # (saga_id, type) 是主键：同一个 Saga 只能扣一次
        inventory_db.execute("INSERT INTO stock_log VALUES (?, 'DEDUCT', ?, ?)", (c.saga_id, c.product_id, c.quantity))
        n = inventory_db.execute("UPDATE stock SET available = available - ? WHERE product_id = ? AND available >= ?",
                                 (c.quantity, c.product_id, c.quantity)).rowcount
        if n == 0:
            inventory_db.execute("ROLLBACK")
            raise StepFailed("库存不足")
        inventory_db.execute("COMMIT")
    except sqlite3.IntegrityError:          # 重复调用：已经扣过了，幂等返回
        inventory_db.execute("ROLLBACK")
        return "已经扣过了（幂等）"
    return f"库存 -{c.quantity}"
```

**2. 失败的那一步也要补偿**：如果扣款「超时」了，你不知道钱到底扣没扣。所以补偿时**从失败的那一步开始**倒着补。补偿方法先查流水，没有流水就是「空补偿」（和 TCC 的空回滚是一回事），直接返回成功：

```python
def refund(c: Ctx) -> str:
    paid = one(account_db, "SELECT amount FROM account_log WHERE saga_id = ? AND type = 'PAY'", c.saga_id)
    if paid is None:
        return "空补偿：没有扣款记录"
    # ……插入 REFUND 流水（防重复退款）+ 加回余额，同一个本地事务
```

看演示里「扣款超时」这个场景，钱其实已经扣了，补偿把它退了回来：

```
   【扣款超时：其实钱已经扣了】结果：COMPENSATED
     执行 创建订单：OK，订单 4 待确认
     执行 扣库存：OK，库存 -1
     执行 扣款：FAILED，调用超时（其实已经扣款成功）
     补偿 扣款：OK，余额 +100
     补偿 扣库存：OK，库存 +1
     补偿 创建订单：OK，订单已取消
```

而「余额不足」时，扣款根本没发生，补偿扣款就是空补偿：

```
   【余额不足（买 5000 元的东西）】结果：COMPENSATED
     执行 创建订单：OK，订单 3 待确认
     执行 扣库存：OK，库存 -1
     执行 扣款：FAILED，余额不足
     补偿 扣款：OK，空补偿：没有扣款记录
     补偿 扣库存：OK，库存 +1
     补偿 创建订单：OK，订单已取消
```

**3. 每一步都写 Saga 日志**：编排器自己也可能挂。每一步执行前后写 `saga_log`，重启后扫描「没走完」的 Saga，根据日志决定**继续往下做**还是**补偿**。

**4. 补偿不能失败**：补偿失败就重试（指数退避），重试多次还不行就**报警转人工**。这就是为什么补偿操作要设计得「几乎不会失败」：退款、加回库存这种操作，只要服务活着就能成功。

五个场景跑完，最终数据是干净的：

```
   最终：库存 9（初始 10），余额 900（初始 1000），已确认订单 1，已取消订单 4，卡在中间的订单 0
```

### 用框架

自己写编排器，持久化、重试、超时、恢复都要自己做，工作量不小。现成的选择：

- **Seata Saga 模式**：用 JSON 定义状态机（每一步调哪个服务、补偿是什么），Seata 负责执行和恢复。
- **Temporal**（以及它的前身 Cadence）：把整个流程写成普通代码（「工作流」），框架自动持久化每一步的状态，进程挂了在别的机器上从断点继续。Java、Go、Python 都有 SDK。近几年在海外非常流行。
- **Camunda**、**Apache ShardingSphere** 等也提供了相关能力。

### 什么时候用

- **流程长**、步骤多（下单、退款、开户审批）；
- 参与方有**老系统、第三方**，没法改造成 TCC；
- 每一步都能设计出**补偿**，并且业务能接受中间状态短暂可见。

---

## 5.4.8 本地消息表：互联网最常用的方案

### 先回到双写问题

前面说了，「写数据库 + 发消息」是最常见的分布式事务。把发消息放在事务里面、外面、前面、后面，都有问题：

| 顺序 | 出问题的情况 | 后果 |
| --- | --- | --- |
| 先发消息，再提交数据库 | 消息发了，数据库提交失败 | 下游处理了一个不存在的订单 |
| 先提交数据库，再发消息 | 提交了，发消息失败 / 进程挂了 | 消息丢了，下游永远不知道 |
| 在事务里发消息 | 发完消息，提交失败；或者发消息超时，其实发出去了 | 同上两种都可能 |

本质问题和 5.2 缓存一致性一样：**两个系统，没法放进一个事务**。

### 思路：把「发消息」变成「写数据库」

本地消息表（英文叫 **Transactional Outbox**，发件箱模式）的思路是：既然数据库和消息队列没法放进一个事务，那就**先别发消息，把「要发的消息」写进同一个数据库**。

1. 在业务库里建一张**消息表**（outbox）。
2. 业务操作和「插入一条待发消息」放在**同一个本地事务**里。要么订单和消息都在，要么都不在。
3. 一个**后台投递任务**（relay）不断扫描消息表，把状态是 `NEW` 的消息发到 Kafka，发成功了改成 `SENT`。
4. 发送失败就留着 `NEW`，下一轮再发。
5. 消费者按消息 id **去重**（5.3），因为投递任务可能会重复发。

```mermaid
sequenceDiagram
    autonumber
    participant U as 用户
    participant O as 订单服务
    participant DB as 订单库（orders + outbox）
    participant R as 投递任务
    participant K as Kafka
    participant P as 积分服务
    U->>O: 下单
    O->>DB: BEGIN；插入订单；插入待发消息（NEW）；COMMIT
    O-->>U: 下单成功
    loop 每 500 毫秒
        R->>DB: 查 status = NEW 的消息
        R->>K: 发送
        K-->>R: 成功
        R->>DB: 标记 SENT
    end
    K->>P: 投递消息
    P->>P: 按 eventId 去重，加积分
```

用婚宴的比喻：店员不是一订好宴会厅就打电话，而是**在账本上记一笔「待通知花店」**，记账和订宴会厅是一起做的。然后有人专门负责翻账本打电话，打不通就过会儿再打，直到打通为止。

### 代码

建表：

```sql
CREATE TABLE outbox (
    id        BIGINT AUTO_INCREMENT PRIMARY KEY,   -- 投递时按 id 顺序发
    event_id  VARCHAR(64) NOT NULL UNIQUE,         -- 消息唯一 id，下游拿它去重
    topic     VARCHAR(64) NOT NULL,
    payload   VARCHAR(1000) NOT NULL,
    status    VARCHAR(8) NOT NULL DEFAULT 'NEW',   -- NEW 待投递 / SENT 已投递
    retries   INT NOT NULL DEFAULT 0
);
```

下单：订单和消息在同一个事务（Java 用 `TransactionTemplate`，也可以用 `@Transactional`）：

```java
public Map<String, Object> createOrderOutbox(long userId, int amount) {
    String eventId = UUID.randomUUID().toString().replace("-", "");
    long orderId = dbs.order.tx().execute(status -> {
        long id = insertOrder(userId, amount, "outbox");
        dbs.order.jdbc().update("INSERT INTO outbox(event_id, topic, payload) VALUES (?, ?, ?)",
                eventId, TOPIC, event(eventId, id, userId, amount));
        return id;                      // 回调正常返回就提交：订单和消息要么都在，要么都不在
    });
    return Map.of("orderId", orderId, "eventId", eventId, "message", "下单成功，消息已写入本地消息表，等待投递");
}
```

投递任务：

```java
@Scheduled(fixedDelay = 500)
public synchronized void relay() {
    List<Map<String, Object>> rows = dbs.order.jdbc().queryForList(
            "SELECT event_id, topic, payload FROM outbox WHERE status = 'NEW' ORDER BY id LIMIT 100");
    for (Map<String, Object> row : rows) {
        try {
            kafka.send(topic, key, payload).get(5, TimeUnit.SECONDS);   // 等 Kafka 确认
        } catch (Exception e) {
            // retries + 1，留着 NEW，下一轮再试
            continue;
        }
        // 发送成功，标记 SENT。如果在这一行之前进程挂了，下一轮会重发 → 消费者要去重
        dbs.order.jdbc().update("UPDATE outbox SET status = 'SENT' WHERE event_id = ?", eventId);
    }
}
```

Python 版是一个 `asyncio` 后台任务，逻辑一模一样（`app/outbox.py`）。

### 演示：Kafka 挂了也不影响下单

```
3) Kafka 挂了：下单照常成功，消息留在本地消息表里，Kafka 恢复后自动补发
   HTTP 201：下单成功，消息已写入本地消息表，等待投递
   HTTP 201：下单成功，消息已写入本地消息表，等待投递
   Kafka 不可用期间：
   订单 2 个｜消息：待投递 2，已投递 0｜积分合计 0｜跳过的重复消息 0
   投递任务一直在重试：是
   Kafka 恢复以后：
   订单 2 个｜消息：待投递 0，已投递 2｜积分合计 300｜跳过的重复消息 0
```

这是本地消息表一个容易被忽略的好处：**下单不再依赖 Kafka 的可用性**。Kafka 挂了几分钟，用户无感知，消息只是晚点到。

### 演示：重复投递，靠消费者去重

投递任务「发送成功」和「标记 SENT」之间挂了，下一轮会重发：

```
4) 消息发出去了，但还没标记「已投递」进程就挂了：下一轮会重复发
   HTTP 201：下单成功，消息已写入本地消息表，等待投递
   订单 1 个｜消息：待投递 0，已投递 1｜积分合计 100｜跳过的重复消息 1
   ← 消息投递了两次，积分只加了一次：靠的是消费者按 eventId 去重（5.3）
```

所以本地消息表提供的是**至少一次**（at least once）投递。「恰好一次」的效果，是「至少一次」加上「消费者幂等」拼出来的。这句话在整个分布式系统里反复出现，值得记住：

> **至少一次投递 + 幂等消费 = 效果上的恰好一次。**

### 生产环境要注意的细节

- **轮询的压力**：投递任务不停 `SELECT ... WHERE status = 'NEW'`，要在 `status` 上建索引（或者 `(status, id)` 联合索引）；消息量大时，可以在下单提交后**立刻异步发一次**，轮询只作为兜底。
- **多实例重复投递**：订单服务部署了多台，每台都跑投递任务，会抢同一批消息。用 `SELECT ... FOR UPDATE SKIP LOCKED`（MySQL 8.0、PostgreSQL 支持），或者按 `id % 实例数` 分片，或者用分布式锁（5.6）只让一台跑。
- **顺序**：同一个订单的多条消息要按顺序发，Kafka 的 key 用订单号（同一个 key 进同一个分区）。
- **清理**：`SENT` 的消息定期删除或归档，不然表会越来越大。
- **监控**：`NEW` 状态的消息积压数、最大重试次数，要有告警。重试很多次都发不出去的，进「死信」人工处理。
- **用 CDC 代替轮询**：5.2 讲过的 Debezium 可以直接读 binlog，看到 outbox 表有新插入就发到 Kafka，不用写投递任务。Debezium 专门提供了 **Outbox Event Router**。延迟更低，对数据库没有轮询压力。

### 什么时候用

- **下游的操作「一定能成功」**，只是不确定什么时候成功：加积分、发通知、更新搜索索引、同步数据到数仓；
- 能接受**秒级延迟**；
- **不需要回滚上游**：如果下游可能失败并且需要撤销上游（比如库存不足要取消订单），本地消息表不够，要用 Saga 或 TCC。

这是**互联网业务里使用最广的分布式事务方案**。原因很简单：只需要一张表、一个定时任务，没有额外的中间件，任何语言都能实现。

---

## 5.4.9 RocketMQ 事务消息：把本地消息表做进消息队列

本地消息表需要你自己建表、写投递任务。RocketMQ 把这件事做进了消息队列里，叫**事务消息**。

### 流程

```mermaid
sequenceDiagram
    autonumber
    participant O as 订单服务
    participant MQ as RocketMQ
    participant DB as 订单库
    participant P as 积分服务
    O->>MQ: 1. 发送「半消息」（消费者看不到）
    MQ-->>O: 收到
    O->>DB: 2. 执行本地事务：插入订单
    alt 本地事务成功
        O->>MQ: 3. Commit：消息对消费者可见
        MQ->>P: 投递
    else 本地事务失败
        O->>MQ: 3. Rollback：丢弃半消息
    end
    Note over MQ,O: 第 3 步如果没收到（订单服务挂了）
    MQ->>O: 4. 回查：订单 1001 的本地事务成功了吗？
    O->>DB: 查订单在不在
    O-->>MQ: 在，Commit
```

关键在于第 4 步**回查**：RocketMQ 一段时间没收到 Commit 或 Rollback，会主动来问生产者。所以生产者要实现一个「回查接口」，**根据业务数据判断本地事务有没有成功**（比如查订单表里有没有这个订单）。

Java 代码大致是：

```java
// 发送事务消息
rocketMQTemplate.sendMessageInTransaction("order-created", message, orderRequest);

@RocketMQTransactionListener
class OrderTxListener implements RocketMQLocalTransactionListener {
    // 第 2 步：执行本地事务
    public RocketMQLocalTransactionState executeLocalTransaction(Message msg, Object arg) {
        try {
            orderService.create((OrderRequest) arg);
            return RocketMQLocalTransactionState.COMMIT;
        } catch (Exception e) {
            return RocketMQLocalTransactionState.ROLLBACK;
        }
    }

    // 第 4 步：回查。必须根据业务数据判断，不能依赖内存状态
    public RocketMQLocalTransactionState checkLocalTransaction(Message msg) {
        String orderNo = msg.getHeaders().get("orderNo", String.class);
        return orderMapper.exists(orderNo) ? RocketMQLocalTransactionState.COMMIT
                                           : RocketMQLocalTransactionState.ROLLBACK;
    }
}
```

### 和本地消息表比

| | 本地消息表 | RocketMQ 事务消息 |
| --- | --- | --- |
| 额外的表 | 要建 outbox 表 | 不用（但回查需要能从业务数据判断状态） |
| 投递任务 | 自己写或用 Debezium | RocketMQ 负责 |
| 依赖 | 任何消息队列都行，甚至不用消息队列（直接调 HTTP） | 必须用 RocketMQ |
| 消息队列挂了 | 不影响下单，消息稍后补发 | 第 1 步发半消息失败，下单也失败 |
| 消费者去重 | 要 | 要 |

Kafka 也有「事务」功能，但它解决的是「从 Kafka 读、处理、写回 Kafka」的原子性，**不能**把 MySQL 和 Kafka 绑在一起。所以用 Kafka 的团队，一般用本地消息表或 Debezium Outbox。

---

## 5.4.10 最大努力通知和对账

还有一种更「松」的方案，叫**最大努力通知**：上游尽最大努力通知下游，按一定的策略重试（比如 1 分钟、5 分钟、30 分钟、2 小时……），重试一定次数后放弃；同时提供一个**查询接口**，下游没收到通知时可以主动来查。

你最熟悉的例子：**支付宝、微信支付的支付结果回调**（5.3 讲过）。它们会重发十几次，但不保证你一定收到。所以你的系统还要**主动查询**订单的支付状态，作为兜底。

这引出了所有分布式事务方案共同的最后一道防线：**对账**。

- 每天（或每小时）跑一个任务，比对两边的数据：已支付订单 vs 支付流水，库存流水 vs 订单明细，积分流水 vs 已完成订单。
- 对不上的，自动补偿（补发消息、补加积分）或者报警人工处理。

**再好的分布式事务方案，也有想不到的情况：代码 bug、人工改数据、第三方系统出错。对账是你在凌晨三点睡得着觉的原因。**

---

## 5.4.11 完整例子：一个电商下单链路怎么组合使用

真实系统里，**不会只用一种方案**，而是根据每一段的特点组合使用。

### 需求

用户下单购买商品，流程是：

1. 创建订单，**预占库存**（不能超卖）；
2. 用户在 15 分钟内支付，超时未支付自动取消，释放库存；
3. 支付成功后：扣减库存（预占变实扣）、给用户加积分、通知仓库发货、发短信；
4. 用户可以申请退款：退钱、退积分、回补库存、取消发货。

### 逐段分析

**第一段：创建订单 + 预占库存**

- 两件事必须一起成功：有订单没预占，会超卖；预占了没订单，库存被白白占着。
- 并发高（秒杀时尤其高），不能用 2PC。
- 库存服务可以设计「预占」：`available - 1, reserved + 1`。

→ 这就是 TCC 的「Try」。但订单服务和库存服务通常是这样做的，**更轻量**：先调库存服务预占（带订单号做幂等键），成功后再本地创建订单；创建订单失败就调库存服务释放预占。这其实是一个**两步的 Saga**，而 Confirm（预占变实扣）发生在支付成功后。

**第二段：超时未支付取消**

- 用延迟消息（RocketMQ 原生支持，Kafka 可以用定时任务扫描）或者定时任务，15 分钟后检查订单状态。
- 还是 `PENDING` 就取消（状态机，5.3）并释放库存（带订单号幂等）。

**第三段：支付成功后的一系列动作**

- 支付回调用状态机保证幂等（5.3），订单改成 `PAID`。
- 后面的动作（库存实扣、加积分、通知发货、发短信）**一定要做，但不需要和支付「同时」完成**，也**不需要回滚支付**。

→ 典型的**本地消息表 / 事务消息**：订单改成 `PAID` 和「插入 order-paid 消息」在同一个本地事务。库存、积分、仓储、短信四个服务各自订阅、各自去重。

**第四段：退款**

- 步骤多：退钱（调支付平台退款接口）、退积分、回补库存、取消发货。
- 有第三方（支付平台），没法 TCC。
- 某一步失败（比如已经发货了，没法取消），需要人工介入或转「退货退款」流程。

→ **编排式 Saga**，或者用工作流引擎（Temporal、Seata Saga 状态机）实现。

**兜底**

- 支付平台主动查单（最大努力通知的兜底）；
- 每天对账：订单、支付流水、库存流水、积分流水。

### 最终架构

```mermaid
flowchart TB
    subgraph 下单
        A1[库存服务：预占<br>订单号幂等] --> A2[订单服务：创建 PENDING 订单]
        A2 -. 失败 .-> A3[释放预占]
    end
    subgraph 超时取消
        B1[延迟消息 / 定时任务] --> B2[状态机：PENDING → CANCELLED<br>释放预占]
    end
    subgraph 支付成功
        C1[支付回调：状态机 PENDING → PAID<br>+ 插入 outbox 消息，同一事务] --> C2[(Kafka / RocketMQ)]
        C2 --> C3[库存：预占变实扣]
        C2 --> C4[积分：加积分]
        C2 --> C5[仓储：创建发货单]
        C2 --> C6[短信：通知用户]
    end
    subgraph 退款
        D1[Saga 编排：退钱 → 退积分 → 回补库存 → 取消发货]
    end
    E[每日对账] -.-> 下单
    E -.-> 支付成功
    E -.-> 退款
```

可以看到：**真正用到「分布式事务框架」的地方很少**，大部分靠的是「本地事务 + 消息 + 幂等 + 状态机 + 对账」这几样基本功。

---

## 5.4.12 配套代码怎么跑

代码在 [code/05-distributed/distributed-tx](../../code/05-distributed/distributed-tx/)：

```bash
cd code/05-distributed/distributed-tx
docker compose up --build                       # Kafka + Java 版（8080）+ Python 版（8000）
python scripts/demo.py                          # 测 Python 版
python scripts/demo.py http://localhost:8080    # 测 Java 版

cd skeletons                                    # TCC 和 2PC 骨架，不需要 Kafka
java TccDemo.java && java TwoPhaseCommitDemo.java
python tcc_demo.py && python two_pc_demo.py
```

为了让你一条命令就能跑起来，四个服务放在同一个进程里，但**每个服务一个独立的内存数据库**（Java 四个 H2，Python 四个 SQLite 连接）。一个库上的事务管不到另一个库，和真实的跨库场景一样。

对照表：

| 本节内容 | Java | Python |
| --- | --- | --- |
| 双写问题（反面教材） | `OutboxService#createOrderNaive` | `outbox.create_order_naive` |
| 本地消息表：下单 | `OutboxService#createOrderOutbox` | `outbox.create_order_outbox` |
| 本地消息表：投递任务 | `OutboxService#relay`（`@Scheduled`） | `outbox.relay_once` / `relay_loop` |
| 消费者去重 | `PointsConsumer`（`@KafkaListener`） | `outbox.handle_order_created` |
| Saga 编排、补偿、空补偿 | `SagaOrchestrator` | `saga.py` |
| TCC 骨架 | `skeletons/TccDemo.java` | `skeletons/tcc_demo.py` |
| 2PC 骨架 | `skeletons/TwoPhaseCommitDemo.java` | `skeletons/two_pc_demo.py` |

可以动手试的几件事：

- 用 `POST /admin/relay?mode=fail` 模拟 Kafka 挂了，多下几单，再切回 `ok`，看积分是不是一个不少。
- 把 `PointsConsumer` 里的去重去掉，再跑演示 4，看积分是不是多加了。
- 在 Saga 里加一步「发优惠券」，想一想它的补偿是什么，放在第几步。

---

## 5.4.13 怎么选：对比表和决策树

### 方案对比

| 方案 | 一致性 | 性能 | 业务侵入 | 实现复杂度 | 典型工具 | 适合 |
| --- | --- | --- | --- | --- | --- | --- |
| 2PC / XA | 强一致 | 差（全程锁） | 低 | 低（用框架） | MySQL XA、Seata XA、Atomikos | 少量数据库、低并发、强一致硬要求 |
| Seata AT | 最终一致（有全局锁） | 中 | 低 | 中（要运维 Seata Server） | Seata | 都是 MySQL、想少改代码 |
| TCC | 最终一致（预留期间隔离好） | 好 | 高（三个接口 + 改表） | 高 | Seata TCC、自研 | 扣库存、扣余额等资源类操作，高并发 |
| Saga | 最终一致（中间态可见） | 好 | 中（要写补偿） | 中 | Seata Saga、Temporal、自研编排器 | 长流程、有第三方、能设计补偿 |
| 本地消息表 | 最终一致 | 好 | 低（一张表 + 投递任务） | 低 | 自研、Debezium Outbox | 下游一定能成功、不需要回滚上游 |
| 事务消息 | 最终一致 | 好 | 低（要写回查） | 低 | RocketMQ | 同上，已经在用 RocketMQ |
| 最大努力通知 | 最终一致（可能放弃） | 好 | 低 | 低 | 回调 + 查询接口 | 跨公司通知（支付回调） |

### 决策树

```mermaid
flowchart TD
    Q0{真的需要跨服务原子吗？<br>能不能调整服务边界} -->|能调整| N0[放进同一个服务、同一个库<br>用本地事务]
    Q0 -->|必须跨| Q1{能接受最终一致吗？<br>秒级延迟、中间状态短暂可见}
    Q1 -->|不能，必须强一致| Q1a{参与方都是数据库<br>且并发不高？}
    Q1a -->|是| A1[2PC / XA<br>Seata XA 或 AT]
    Q1a -->|否| A1b[重新审视需求<br>通常可以改成 TCC]
    Q1 -->|能| Q2{下游失败时<br>需要撤销上游吗？}
    Q2 -->|不需要：下游一定能成功<br>只是可能晚一点| Q3{在用 RocketMQ 吗？}
    Q3 -->|是| A2[事务消息]
    Q3 -->|否| A3[本地消息表<br>或 Debezium Outbox]
    Q2 -->|需要| Q4{操作是「资源类」<br>能设计预留，且对并发要求高？}
    Q4 -->|是| A4[TCC]
    Q4 -->|否：流程长、有第三方| A5[Saga 编排<br>Seata Saga / Temporal]
    A2 --> Z[所有方案：参与方幂等 + 对账兜底]
    A3 --> Z
    A4 --> Z
    A5 --> Z
    A1 --> Z
```

### 信号清单

**该认真考虑分布式事务的信号**：

- 一个用户操作要改两个以上服务的数据，而且出错会造成**钱、库存、积分**对不上；
- 有「写数据库 + 发消息」的代码（几乎一定有）；
- 线上出现过「订单有了，积分没加」「扣了钱，订单没变」这类问题，靠人工修数据；
- 跨服务调用有重试、有超时。

**可以先不上框架的信号**：

- 大部分跨服务操作都能接受最终一致；
- 团队规模小，没有人力运维 Seata Server；
- 有对账，出了问题能发现、能修。这时**本地消息表 + 幂等 + 对账**就能覆盖九成场景。

---

## 常见误区

### 误区一：「上了 Seata，分布式事务就不用管了」

Seata AT 解决的是「几个 MySQL 之间」的一致性，管不了 Redis、Kafka、第三方接口；它有全局锁，热点数据并发上不去；Seata Server 本身挂了，所有全局事务都受影响。框架是工具，**服务边界、幂等、对账**这些基本功一样不能少。

### 误区二：「在 `@Transactional` 方法里调用远程服务，异常了就会一起回滚」

`@Transactional` 只管当前数据源。远程服务已经在它自己的库里提交了，你回滚不了它。更糟的是，远程调用慢会让本地事务一直开着，占着数据库连接和行锁。**远程调用尽量不要放在本地事务里**。

### 误区三：「在事务提交之后发消息就安全了」

提交之后、发消息之前，进程可能被 kill，机器可能断电，Kafka 可能正好不可用。消息就丢了。用 `TransactionSynchronization.afterCommit` 只能减少问题，不能消除问题。**要可靠，就用本地消息表或事务消息**。

### 误区四：「Saga 的补偿就是回滚」

补偿是一个新的业务操作，不是「当作没发生」。扣款和退款是两条流水；发出去的短信收不回来；补偿时余额可能已经被用掉了。**设计 Saga 时要逐步问：补偿是什么、一定能成功吗、中间状态被别人看到会怎样**。

### 误区五：「本地消息表能保证消息只发一次」

不能。投递任务在「发送成功」和「标记 SENT」之间挂了，就会重发。本地消息表保证的是**至少一次**，消费者必须幂等。

### 误区六：「TCC 只要写 Try、Confirm、Cancel 三个方法就行」

不处理幂等、空回滚、悬挂的 TCC 是定时炸弹。网络一抖，就会出现重复扣款、Cancel 报错、资金永久冻结。至少要有一张事务记录表，或者用 Seata 的 `useTCCFence`。

### 误区七：「用 Kafka 事务就能保证数据库和消息一致」

Kafka 的事务管的是「Kafka 读 + 处理 + Kafka 写」，不包括 MySQL。要把 MySQL 和 Kafka 绑在一起，用本地消息表或 Debezium Outbox。

---

## 检查清单

设计一个跨服务的业务操作时，逐条过一遍：

- [ ] 这几个操作**真的**需要原子吗？能不能通过调整服务边界，放进一个本地事务？
- [ ] 能接受最终一致吗？能接受多长的延迟？中间状态被看到会怎样？
- [ ] 有没有「写数据库 + 发消息」的地方？是不是用了本地消息表或事务消息？
- [ ] 下游失败时需要撤销上游吗？需要的话，选的是 TCC 还是 Saga？
- [ ] 每个参与方的每个操作（包括 Confirm、Cancel、补偿）是不是都幂等？幂等键是什么？
- [ ] TCC：空回滚、悬挂有没有处理？
- [ ] Saga：每一步的补偿是什么？补偿能不能保证成功？补偿不了的操作是不是放在了最后？
- [ ] 失败的那一步有没有补偿（应对「超时但其实成功了」）？
- [ ] 编排器 / 投递任务挂了，重启后能不能从日志或消息表恢复？
- [ ] 投递任务多实例部署时，会不会抢同一批消息？
- [ ] 消息积压、补偿失败、重试次数过多，有没有监控和告警？
- [ ] 有没有对账任务？对不上时谁处理？

---

## 练习

**练习 1**：下面的代码有什么问题？请改成可靠的写法。

```java
@Transactional
public void pay(long orderId) {
    orderMapper.updateStatus(orderId, "PAID");
    kafkaTemplate.send("order-paid", String.valueOf(orderId));
}
```

<details>
<summary>参考答案</summary>

这是典型的双写问题：

- `kafkaTemplate.send` 是异步的，返回时消息不一定发出去了；就算用 `.get()` 等到发送成功，之后事务提交失败，下游会收到一个「订单其实没支付」的消息。
- 反过来，事务提交了，消息因为 Kafka 抖动没发出去，下游（发货、积分）永远不知道。

改法：用本地消息表。

```java
@Transactional
public void pay(long orderId) {
    int n = orderMapper.updateStatus(orderId, "PENDING", "PAID");   // 状态机，5.3
    if (n == 0) return;                                             // 重复回调，幂等
    outboxMapper.insert(new OutboxEvent(UUID.randomUUID(), "order-paid", json(orderId)));
}
// 另有投递任务把 outbox 里的 NEW 消息发到 Kafka；消费者按 eventId 去重
```

如果在用 RocketMQ，也可以用事务消息，回查接口查订单状态是不是 `PAID`。

</details>

**练习 2**：TCC 的 Cancel 接口收到请求时，发现没有对应的 Try 记录。这是什么情况？应该怎么处理？如果处理成「直接报错」，会发生什么？

<details>
<summary>参考答案</summary>

这是**空回滚**：Try 请求丢了或者超时了，参与者根本没执行 Try，协调者认为失败，发来了 Cancel。

处理：正常返回成功，同时**插入一条「已取消」的事务记录**，以便之后迟到的 Try 看到它就拒绝执行（防悬挂）。

如果直接报错：协调者认为 Cancel 失败，会**一直重试**，全局事务一直结束不了，日志里全是报错，最后要人工介入。

</details>

**练习 3**：用 Saga 实现「下单 → 扣库存 → 扣款 → 发送下单成功短信 → 创建运单」。有什么不合理的地方？怎么调整？

<details>
<summary>参考答案</summary>

「发送短信」是**没法补偿**的：短信发出去就收不回来。如果之后「创建运单」失败，要补偿前面的步骤，用户却已经收到了「下单成功」的短信。

调整：

1. 把发短信放到**最后一步**，前面全部成功再发。
2. 更好的做法：发短信根本不放进 Saga，而是 Saga 成功后通过本地消息表发一个「订单已确认」消息，短信服务订阅后发送。这样发短信失败也不影响订单。

原则：**补偿代价大或者不能补偿的操作，往后放，或者移出事务**。

</details>

**练习 4**：本地消息表的投递任务部署了 3 个实例，发现下游偶尔收到同一条消息 3 次。为什么？有哪些办法？

<details>
<summary>参考答案</summary>

3 个实例同时 `SELECT ... WHERE status = 'NEW'`，查到同一批消息，各自发了一遍。

办法（可以组合）：

1. **消费者幂等**（必须有，这是兜底）。
2. 用 `SELECT ... FOR UPDATE SKIP LOCKED`，每个实例只锁定并处理别人没锁的行（MySQL 8.0、PostgreSQL 支持）。
3. 按 `id % 3` 分片，每个实例只处理自己那一片。
4. 用分布式锁（5.6）或者 XXL-JOB 这类调度平台，保证同一时间只有一个实例在跑。
5. 换成 Debezium 读 binlog，不用轮询。

</details>

**练习 5**：一个转账功能：A 银行账户（在账户服务）转 100 元到 B 的余额宝（在理财服务），两个服务两个库。你会选哪种方案？说说理由。

<details>
<summary>参考答案</summary>

分析：

- 涉及钱，两边对不上会出资损；
- 「转入余额宝」这个操作**几乎一定能成功**（只要账户存在），不太需要撤销转出；
- 并发不算极高，但也不想用 2PC 锁住账户。

推荐：**本地消息表（或事务消息）+ 幂等 + 对账**。

1. 账户服务：一个本地事务里扣 A 的余额、写一条转账流水（状态「转出成功」）、写一条 outbox 消息。
2. 理财服务：消费消息，按转账流水号幂等，给 B 加余额。
3. 如果理财服务那边真的失败了（比如账户被冻结），发一个「转入失败」消息回来，账户服务做退款（这就是一个两步的 Saga）。
4. 每日对账：转出流水和转入流水一一对应。

如果业务要求「转出和转入必须同时可见」（比如用户在转账过程中不能看到钱消失了），可以考虑 TCC：Try 冻结 A 的 100 元、在 B 记一笔「待入账」；Confirm 扣掉冻结并入账。代价是两边都要改表、写三个接口。

</details>

---

## 本节小结

1. 拆服务以后，一个业务操作跨了多个库，`@Transactional` 管不住了；**写数据库 + 发消息**是最常见的分布式事务。
2. **能不用就不用**：先看能不能调整服务边界、能不能接受最终一致。
3. **2PC / XA** 强一致，但全程锁、协调者单点，互联网高并发链路基本不用；**Seata AT** 自动生成回滚 SQL，上手快但有全局锁。
4. **TCC** 把「预留」做进业务，并发好，但代码量大，必须处理**幂等、空回滚、悬挂**。
5. **Saga** 每步直接提交、失败倒着补偿，适合长流程和有第三方的场景；**补偿不等于回滚**，失败的那一步也要补偿。
6. **本地消息表 / 事务消息**把「发消息」变成「写本地库」，是互联网最常用的方案；**至少一次投递 + 幂等消费 = 效果上的恰好一次**。
7. 所有方案都建立在**幂等**上，最后一道防线是**对账**。

---

**上一节**：[5.3 幂等](./03-idempotency.md) ｜ **本章导读**：[第 5 章](./README.md) ｜ **下一节**：[5.5 限流、熔断、降级](./05-rate-limit-circuit-breaker.md)
