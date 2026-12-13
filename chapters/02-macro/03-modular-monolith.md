# 2.3 模块化单体：一个厨房里分出独立的灶台

> 📺 配套视频：[videos/ch02-03-modular-monolith.mp4](../../videos/ch02-03-modular-monolith.mp4) ｜ 💻 代码：[code/02-macro/modular-monolith](../../code/02-macro/modular-monolith/)

学完这一节，你应该能回答：

1. 2.2 的分层单体为什么会「层次清楚，业务一团乱」？模块化单体怎么解决？
2. 一个「模块」由哪几样东西组成？什么叫**公开接口**、什么叫**内部实现**？
3. 模块之间什么时候**直接调用**，什么时候**发事件**？事件为什么不会丢？
4. 怎么用 **Spring Modulith**、**import-linter** 让模块边界自动生效？
5. **什么时候选模块化单体，什么时候别选**？它和分层、微服务怎么取舍？

---

## 2.3.1 先打个比方：一个厨房，几个独立的灶台

还记得 2.2 的大餐厅吗？前台、后厨、仓库分了工，比小饭馆整齐多了。

可是生意越做越大，菜单从 20 道菜涨到 200 道。后厨里十几个厨师挤在一起：

- 做川菜的师傅顺手拿走了面点师傅泡好的面，面点师傅找不着，只好重泡；
- 凉菜师傅改了冰箱里调料的摆法，炒菜师傅拿错了糖和盐；
- 新来的厨师想学做面点，结果发现面点的原料散落在整个厨房的六个角落。

问题不在「前台、后厨、仓库」这种分工，而是**后厨内部**没有边界。

聪明的老板这样改：

- 后厨还是**一个厨房**（不用多租店面、不用多雇传菜员），
- 但划出几个**独立的灶台**：热菜台、面点台、凉菜台，
- 每个灶台有**自己的冰箱和调料**，别的灶台不许伸手拿，
- 热菜台需要面点台的东西，只能从**窗口递单子**（公开接口）；
- 有些事不用直接找人：热菜台出了一道菜，喊一嗓子「3 号桌的菜齐了」（广播事件），传菜员、收银台各自听到后各干各的。

这就是**模块化单体**：

| 比喻 | 软件里 |
| --- | --- |
| 一个厨房 | 一个进程、一次部署（还是单体） |
| 独立的灶台 | 按业务划分的模块：商品、库存、订单、通知 |
| 自己的冰箱 | 模块自己的表，别的模块不能直接读写 |
| 窗口递单子 | 模块的公开接口（Java 接口、Python 函数） |
| 喊一嗓子 | 发布事件，谁关心谁订阅 |
| 灶台内部怎么摆 | 模块的内部实现，可以随便改，不影响别人 |

---

## 2.3.2 痛点：2.2 的分层单体长大以后

2.2 节最后提到一个坑：**按技术分层，业务边界消失**。我们来看看它在电商里长什么样。

假设项目做了一年，`service` 包里有这些类：

```
service/
├── OrderService.java        依赖：ProductRepository、StockRepository、OrderRepository、UserRepository、CouponRepository……
├── StockService.java        依赖：StockRepository、OrderRepository（查待发货）
├── CouponService.java       依赖：CouponRepository、OrderRepository、UserService
├── UserService.java         依赖：UserRepository、OrderService（查会员等级）
└── ……再加 40 个
```

每个类单独看都没问题，放在一起是这样：

```mermaid
flowchart LR
    OS[OrderService] --> SR[(StockRepository)]
    OS --> UR[(UserRepository)]
    US[UserService] --> OS
    CS[CouponService] --> US
    CS --> OR[(OrderRepository)]
    SS[StockService] --> OR
    OS --> OR
    OS --> CR[(CouponRepository)]
```

后果你可能已经遇到过：

- **改库存的逻辑，要翻十几个类**：因为 `StockRepository` 被到处直接调用，扣库存的 SQL 散落在各个 Service 里。
- **循环依赖**：`UserService` 依赖 `OrderService`，`CouponService` 又依赖 `UserService`……Spring 启动报 `circular reference`，大家只好加 `@Lazy` 糊过去。
- **想拆不敢拆**：老板说「库存要单独做成服务，给线下门店也用」。你一查，`inventory` 相关的表被 23 个地方直接 `JOIN`。
- **新人看不懂**：想了解「库存」这块业务，得在 `controller`、`service`、`repository` 三个大目录里来回找。

注意，这些问题**跟部署方式无关**，是代码组织的问题。所以答案不一定是「拆微服务」，而是先在单体内部把业务边界划清楚。

---

## 2.3.3 模块化单体到底是什么

一句话：**部署上还是一个单体，代码上按业务切成几个边界清楚的模块。**

回忆 2.1 节讲的三个维度：

| 维度 | 2.2 分层单体 | 2.3 模块化单体 | 2.6 微服务 |
| --- | --- | --- | --- |
| 部署 | 一个包 | **一个包** | 多个服务 |
| 代码组织 | 按技术横切 | **按业务纵切** | 按业务切 |
| 模块间通信 | 随便调 | **公开接口 + 进程内事件** | 网络调用 + 消息 |
| 数据库 | 一个库，表随便用 | **一个库，表按模块归属** | 每个服务一个库 |

一个模块由这几样东西组成：

```
inventory 模块
├── 公开接口     InventoryApi、InsufficientStockException   ← 别人只能用这些
├── 内部实现     internal/InventoryService、SQL               ← 别人看不见
├── 自己的数据   inventory_stock 表                           ← 别人不能直接读写
└── 发布/订阅的事件（如果有）
```

### 四条规矩

1. **模块按业务划分**，不按技术。「订单」「库存」是模块，「工具类」「DAO」不是。
2. **只能走公开接口**。别的模块只能调 `InventoryApi`，不能碰 `internal` 里的类，更不能直接写 `inventory_stock` 表。
3. **能广播就别直接调**。下单成功以后要发短信、加积分、通知仓库，订单模块不应该挨个调用它们，而是发布一个 `OrderPlaced` 事件。
4. **依赖不能成环**。订单可以依赖库存，库存就不能再反过来依赖订单。

### 调用还是事件？一个简单的判断

| 问自己 | 用直接调用 | 用事件 |
| --- | --- | --- |
| 我**需要对方的结果**才能继续吗？ | 需要（查商品价格、扣库存成不成功） | 不需要（发短信、加积分） |
| 对方失败了，我也要失败吗？ | 要（库存不够就不能下单） | 不要（短信晚点发没关系） |
| 以后还会加更多「接收方」吗？ | 一般不会 | 经常会（积分、推荐、风控……） |

在电商下单里：**查商品、扣库存**用直接调用，**发短信**用事件。

---

## 2.3.4 完整例子：把下单改成模块化单体

需求还是那个：用户下单 → 查商品 → 扣库存 → 满 300 减 30 → 保存订单 → 发短信。

但这次多了一个产品经理的要求：**短信服务偶尔会挂，挂了不能影响下单；短信必须最终发出去，不能丢。**

### 第 1 步：划模块

先别急着写代码，拿张纸画一下：

```mermaid
flowchart LR
    subgraph 一个进程
        O[order 订单] -->|CatalogApi| C[catalog 商品目录]
        O -->|InventoryApi| I[inventory 库存]
        O -. OrderPlaced 事件 .-> N[notification 通知]
    end
```

检查一下：箭头都是单向的，没有环；`notification` 没有被任何人直接调用，它只订阅事件。

### 第 2 步：目录结构

Java（Spring Modulith 约定：主类所在包下的**每个直接子包就是一个模块**，模块根包里的类型是公开的，`internal` 等子包是内部的）：

```
com/example/shop/
├── ShopApplication.java
├── catalog/
│   ├── CatalogApi.java            ← 公开
│   ├── ProductView.java           ← 公开
│   └── internal/                  ← 内部
├── inventory/
│   ├── InventoryApi.java
│   ├── InsufficientStockException.java
│   └── internal/InventoryService.java
├── order/
│   ├── OrderPlaced.java           ← 公开的只有一个事件
│   └── internal/OrderManagement.java
└── notification/
    └── internal/SmsNotifier.java  ← 什么都不公开
```

Python（约定：子包的 `__init__.py` 是公开接口，下划线开头的 `_internal.py` 是内部实现）：

```
shop/
├── catalog/{__init__.py, _internal.py}
├── inventory/{__init__.py, _internal.py}
├── order/{__init__.py, _internal.py}
├── notification/{__init__.py, _internal.py}
├── shared/{db.py, events.py}      ← 只放技术代码：数据库、事件总线
└── main.py                        ← 把各模块的路由装起来
```

数据库表也按模块加前缀，一眼就能看出归属：

```sql
CREATE TABLE catalog_product (id BIGINT PRIMARY KEY, name VARCHAR(64), price INT);
CREATE TABLE inventory_stock (product_id BIGINT PRIMARY KEY, quantity INT);
CREATE TABLE orders_order (...);
CREATE TABLE orders_line (...);
CREATE TABLE notification_sms (...);
```

### 第 3 步：公开接口要「窄」

库存模块只公开两件事：扣库存、查库存。

```java
// inventory/InventoryApi.java：放在模块根包，所以是公开的
public interface InventoryApi {
    /** 预留（扣减）库存；不够就抛 InsufficientStockException。必须在调用方的事务里执行 */
    void reserve(long productId, int quantity);
    Map<Long, Integer> stockLevels();
}
```

实现类放在 `internal` 里，而且**不是 public 的**：

```java
// inventory/internal/InventoryService.java
@Service
class InventoryService implements InventoryApi {
    @Override
    @Transactional(propagation = Propagation.MANDATORY)   // 必须加入调用方（下单）的事务
    public void reserve(long productId, int quantity) {
        // 带条件的更新：库存够才扣，一条 SQL 完成「判断 + 扣减」，并发下也不会超卖
        int rows = jdbc.update("UPDATE inventory_stock SET quantity = quantity - ? "
                + "WHERE product_id = ? AND quantity >= ?", quantity, productId, quantity);
        if (rows == 0) { /* 查出剩余数量，抛 InsufficientStockException */ }
    }
}
```

`Propagation.MANDATORY` 的意思是「我必须跟着调用方的事务走，没有事务就报错」。这是模块化单体的一大优势：**同一个数据库，本地事务照样能用**。扣库存和写订单要么一起成功，要么一起回滚，不用操心分布式事务。

Python 版对应的公开接口就是 `__init__.py` 里的几个函数：

```python
# shop/inventory/__init__.py
class InsufficientStockError(Exception):
    """库存不足。属于公开接口的一部分，调用方需要捕获它"""

def reserve(product_id: int, quantity: int) -> None:
    from . import _internal          # 公开接口转发给内部实现
    _internal.reserve(product_id, quantity)
```

### 第 4 步：订单模块只认公开接口和事件

```java
// order/internal/OrderManagement.java
@Transactional   // 同一个数据库，一个本地事务就能包住「扣库存 + 写订单 + 记录事件」
public Map<String, Object> placeOrder(String userId, List<Item> items) {
    for (Item item : items) {
        ProductView p = catalog.findProduct(item.productId())      // 1. 走 catalog 的公开接口
                .orElseThrow(() -> new OrderException(404, "商品不存在：" + item.productId()));
        inventory.reserve(p.id(), item.quantity());                  // 2. 走 inventory 的公开接口
        lines.add(new Line(p.id(), p.name(), p.price(), item.quantity()));
    }
    int discount = amount >= 300 ? 30 : 0;
    long orderId = insertOrder(userId, lines, amount, discount);
    // 3. 发布事件：事务提交以后，notification 模块的监听器才会异步收到它
    events.publishEvent(new OrderPlaced(orderId, userId, amount - discount));
    ...
}
```

注意它**没有**做什么：

- 没有 `import` 任何 `internal` 包里的东西；
- 没有写一行 `inventory_stock` 的 SQL；
- 没有调用任何「发短信」的方法，甚至不知道通知模块存在。

事件本身就是一个简单的记录：

```java
// order/OrderPlaced.java：order 模块对外公开的「广播」
public record OrderPlaced(long orderId, String userId, int total) {}
```

### 第 5 步：通知模块订阅事件

```java
// notification/internal/SmsNotifier.java
@ApplicationModuleListener
void on(OrderPlaced event) {
    if (smsSwitch.broken) {
        throw new IllegalStateException("短信服务不可用");
    }
    String text = "您的订单 " + event.orderId() + " 已创建，应付 " + event.total() + " 元";
    jdbc.update("INSERT INTO notification_sms (user_id, text) VALUES (?, ?)", event.userId(), text);
}
```

`@ApplicationModuleListener` 是 Spring Modulith 提供的注解，它一个顶三个：

1. **事务提交之后**才执行：下单回滚了，就不会发短信；
2. **异步**执行：下单接口不用等短信发完；
3. 在**自己的新事务**里执行：短信失败，不会把已经提交的订单拖下水。

### 第 6 步：事件为什么不会丢？

如果只是「事务提交后异步执行」，那短信失败这条事件就没了。Spring Modulith 多做了一件事：引入 `spring-modulith-starter-jdbc` 以后，它会在 `event_publication` 表里**登记**每一次事件投递：

```mermaid
sequenceDiagram
    participant O as order 模块
    participant DB as 数据库（同一个）
    participant N as notification 模块
    O->>DB: BEGIN
    O->>DB: 扣库存、写订单
    O->>DB: 登记事件：OrderPlaced → SmsNotifier，未完成
    O->>DB: COMMIT
    Note over O: 下单接口返回 200
    DB-->>N: 提交后，异步投递
    N->>DB: 写短信记录
    N->>DB: 把登记标记为已完成
    Note over N: 如果这里抛异常，登记保持「未完成」，以后可以重发
```

关键在于：**事件登记和订单在同一个本地事务里**，要么都有，要么都没有。所以不会出现「订单有了，事件丢了」的情况。这就是常说的 **发件箱模式（Outbox Pattern）** 的进程内版本，第 5 章讲消息队列时还会再见到它。

Python 版没有现成的框架，我们在 `shop/shared/events.py` 里用一百来行代码实现了同样的思路：发布时在事务里登记，提交后在线程池里投递，成功才标记完成，`resubmit()` 重发失败的。

### 第 7 步：跑起来

```bash
cd code/02-macro/modular-monolith
docker compose up --build                       # 或者按 README 不用 Docker 运行
python scripts/demo.py                          # 测 Python 版
python scripts/demo.py http://localhost:8080    # 测 Java 版
```

两个版本输出一致：

```
1) 正常下单：order 模块发布 OrderPlaced 事件，notification 模块收到后发短信
HTTP 200：订单 1，应付 568
短信： ['给 u1 发短信：您的订单 1 已创建，应付 568 元']

2) 库存不足：扣库存、写订单、登记事件在同一个事务里，一起回滚
HTTP 409：库存不足：商品 3 只剩 2 件
库存（鼠标没被扣）： {'1': 8, '2': 5, '3': 2}
待处理事件： []

3) 短信服务挂了：下单照样成功，事件留在登记表里，不会丢
HTTP 200：订单 2，应付 99
待处理事件：1 个，类型 ['OrderPlaced']
短信（还是只有 1 条）： 1

4) 修好短信服务，把没处理的事件重发一次
重发： {'resubmitted': 1}
短信： ['给 u1 发短信：...568 元', '给 u3 发短信：您的订单 2 已创建，应付 99 元']
待处理事件： []
```

对比 2.1：短信一挂，用户就收到 503，订单回滚。现在下单照常，短信晚一点补上。**故障被关在了通知模块里。**

### 第 8 步：让边界自动生效

规矩写在文档里，三个月后一定有人图省事破坏它。所以要交给工具。

**Java：Spring Modulith 的 `verify()`**

```java
class ModularityTest {
    static final ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

    @Test
    void 模块边界没有被破坏() {
        modules.verify();   // 检查：没有循环依赖；没有人用别的模块的内部类型
    }

    @Test
    void 生成模块文档() {
        new Documenter(modules).writeDocumentation();   // 生成 PlantUML 模块关系图
    }
}
```

我们故意破坏一次：把 `InventoryService` 改成 public，在订单模块里直接注入它。`mvn test` 立刻失败：

```
- Module 'order' depends on non-exposed type
  com.example.shop.inventory.internal.InventoryService within module 'inventory'!
[ERROR] Tests run: 2, Failures: 0, Errors: 1, Skipped: 0
```

**Python：import-linter 的三份契约**

```ini
[importlinter:contract:private]
name = 下划线开头的 _internal 是模块私有的：只有本模块自己能 import
type = private_modules
packages_with_private_modules = shop
ignore_imports =
    shop.main -> shop.*._internal

[importlinter:contract:layers]
name = 模块之间只能单向依赖
type = layers
layers =
    shop.main
    shop.admin | shop.notification
    shop.order
    shop.catalog | shop.inventory
    shop.shared
```

`layers` 契约里，同一行用 `|` 隔开的模块互相**独立**（库存和商品目录不许互相 import），上面一行可以用下面一行，反过来不行。故意破坏一下，`lint-imports` 会准确指出哪一行越界了：

```
- shop.order._internal -> shop.inventory._internal (l.11)
shop.catalog is not allowed to import shop.order:
- shop.catalog._internal -> shop.order (l.7)
```

把这两个检查放进 CI，边界才能守得住。

---

## 2.3.5 好处和代价

| 好处 | 说明 |
| --- | --- |
| 业务边界清楚 | 想了解库存，只看 `inventory` 一个目录 |
| 改动影响可控 | 模块内部随便重构，只要公开接口不变，别人无感 |
| 还能用本地事务 | 扣库存 + 写订单一个事务搞定，不用分布式事务 |
| 部署和运维简单 | 还是一个包，一套监控，一次发布 |
| 故障部分隔离 | 用事件解耦的模块，失败不会拖垮主流程（但进程崩了还是全崩） |
| 给拆分铺路 | 边界清楚的模块，将来拆成微服务时，接口和事件几乎不用改 |

| 代价 | 说明 |
| --- | --- |
| 划模块需要业务理解 | 划错了比不划还难受（详见第 3 章 DDD 的「限界上下文」） |
| 多了接口和事件 | 比随便调多写一些代码 |
| 不能随便 JOIN | 想查「订单 + 商品名」，要么通过接口查，要么在订单里冗余商品名 |
| 事件带来最终一致 | 短信是「稍后」发的，用户可能下单后几秒才收到 |
| 仍然一起部署、一起扩容 | 订单流量大，也只能整个应用一起扩 |
| 需要工具守护 | 没有自动检查，几个月就退化回大泥球 |

---

## 2.3.6 什么时候选模块化单体

### 适合的信号

| 信号 | 说明 |
| --- | --- |
| 业务能清楚地分成几块，而且还在长大 | 订单、库存、支付、会员各有一套规则 |
| 团队 3 到 30 人，共用一个代码库 | 人多到会互相踩脚，但还没多到必须独立发布 |
| 分层单体里 Service 互相调用成网 | 2.2 的坑三已经出现 |
| 将来**可能**要拆微服务，但现在说不准拆哪块 | 先把边界划清，拆的时候成本最低 |
| 新项目，不想一开始就上微服务 | 很多团队的推荐起点 |

### 不适合的信号

| 信号 | 往哪走 |
| --- | --- |
| 项目很小，十几个接口，一两个人维护 | 2.2 分层就够了 |
| 业务边界还看不清（早期探索、频繁转向） | 先分层，等边界稳定了再切模块 |
| 不同部分的**扩容需求**差别巨大（搜索要 50 台，后台只要 1 台） | 把那一块拆出去：2.6 微服务 |
| 多个团队需要**独立发布**，一起发版天天打架 | 2.6 微服务 |
| 某块要用完全不同的技术栈（比如推荐用 Python 做模型） | 那一块单独成服务 |

### 决策树

```mermaid
flowchart TD
    A[一个应用怎么组织?] --> B{接口少于二三十个<br/>一两个人维护?}
    B -- 是 --> L[2.2 分层就够了]
    B -- 否 --> C{业务能分成几块<br/>而且边界比较稳定?}
    C -- 否 --> L2[先分层<br/>边界稳定后再切模块]
    C -- 是 --> D{有模块需要独立扩容<br/>或者独立发布?}
    D -- 否 --> MM[模块化单体<br/>本节]
    D -- 是 --> E{只有一两块这样?}
    E -- 是 --> MIX[模块化单体为主<br/>把那一两块拆成服务]
    E -- 否 --> MS[2.6 微服务]
```

---

## 2.3.7 和相邻架构怎么取舍

| 对比 | 分层单体（2.2） | 模块化单体（本节） | 微服务（2.6） |
| --- | --- | --- | --- |
| 部署单元 | 1 个 | 1 个 | 很多个 |
| 业务边界 | 没有，靠自觉 | 有，工具检查 | 有，网络强制隔离 |
| 模块间调用 | 方法调用 | 方法调用（只能走接口） | HTTP / gRPC / 消息 |
| 一次调用的成本 | 纳秒级 | 纳秒级 | 毫秒级，还可能超时 |
| 事务 | 本地事务 | 本地事务 | 分布式事务 / Saga |
| 故障隔离 | 没有 | 部分（事件解耦的地方） | 较好（进程隔离） |
| 独立扩容、独立发布 | 不能 | 不能 | 能 |
| 运维成本 | 低 | 低 | 高（服务发现、链路追踪……） |
| 边界划错了 | 无所谓 | 改代码，一次重构 | 改接口、迁数据、协调多个团队 |

最后一行很关键：**在单体里，划错边界的代价只是一次重构；在微服务里，划错边界的代价可能是几个月。**所以很多架构师建议：**先用模块化单体把边界试出来，再决定拆不拆。**

和六边形架构（2.4）的关系：它们不冲突。模块化单体管「模块和模块之间」，六边形管「一个模块内部，业务核心和数据库、框架之间」。一个复杂模块内部完全可以用六边形来写。

---

## 2.3.8 相关的框架和工具

| 用途 | Java | Python | 其他语言 |
| --- | --- | --- | --- |
| 定义模块、检查边界 | **Spring Modulith**（`ApplicationModules.verify()`） | **import-linter**（`layers`、`private_modules`、`independence` 契约） | Ruby：Shopify 开源的 **Packwerk** |
| 通用架构规则测试 | **ArchUnit**（`slices().should().beFreeOfCycles()`） | import-linter、pytest-archon | .NET：NetArchTest |
| 语言级的模块 | Java 模块系统（JPMS，`module-info.java`）、Maven / Gradle 多模块 | 拆成多个可安装的包（`pyproject.toml`） | Go：`internal` 目录（编译器强制） |
| 进程内事件 | Spring `ApplicationEventPublisher` + Spring Modulith 事件登记 | 自己写（如本例）、blinker | Ruby：ActiveSupport::Notifications |
| 模块文档 | Spring Modulith `Documenter`（生成 PlantUML、C4 图） | import-linter 的依赖图 | |
| 设计方法 | 领域驱动设计（DDD）的限界上下文，见第 3 章；jMolecules 可以给代码标注 DDD 概念 | 同左 | |

几个值得一提的点：

- **Maven 多模块**是一种更「硬」的边界：每个模块一个 `pom.xml`，没声明依赖就根本编译不过。代价是构建配置变多。小团队用 Spring Modulith 的包约定就够了。
- **Go 的 `internal` 目录**由编译器强制，是语言自带的模块化单体工具，值得其他语言羡慕。
- **Django 的 app** 天然就是按业务划分的模块，但它**不检查**边界，app 之间随便 import 模型、随便跨 app 加外键，所以常常需要配合 import-linter。
- **Shopify** 是模块化单体最有名的实践者：一个巨大的 Ruby on Rails 单体，用 Packwerk 划出几百个组件并检查边界，而不是拆成几百个微服务。

---

## 2.3.9 常见误区

**误区一：「模块化单体是拆微服务前的过渡，迟早要拆」**

不一定。很多系统一直是模块化单体，活得很好。拆不拆取决于有没有「独立扩容、独立发布、技术异构」的真实需求，而不是因为「模块化单体听起来不够高级」。

**误区二：「建几个文件夹就叫模块化了」**

文件夹只是外观。真正的模块化有三个标志：**有公开接口和内部实现之分、表按模块归属、有工具自动检查**。缺了最后一条，几个月就会退化。

**误区三：「每个模块必须有自己的数据库」**

不用。同一个数据库、表按模块归属就行，这样还能用本地事务。只要守住「不读写别人的表」，将来真要拆，把表挪到新库里就好。

**误区四：「模块之间全部用事件，耦合最低」**

事件不是越多越好。需要结果的地方（扣库存成不成功）硬用事件，会让流程变成「发出去，等回复事件，超时怎么办」，复杂度暴增。**需要结果就直接调用，只是通知就发事件。**

**误区五：「搞一个 common 模块，大家共用的都往里放」**

`common`（或者 `shared`、`utils`）是模块化单体最常见的漏洞：业务规则一点点挪进去，最后所有模块都依赖它，它又什么都依赖。规矩是：**shared 只放技术代码（数据库连接、事件总线、日期工具），不放任何业务概念。**本例的 import-linter 还专门加了一份契约：`shop.shared` 不许依赖 Web 框架。

---

## 2.3.10 检查清单

- [ ] 模块是按**业务**划分的，不是按技术（controller、dao）划分的
- [ ] 每个模块都能说清楚：公开了哪些接口、发布和订阅了哪些事件
- [ ] 公开接口很「窄」：只暴露别人真正需要的，返回值是专门的视图对象，不是数据库实体
- [ ] 每张表都能说出归哪个模块管，表名带模块前缀
- [ ] 没有一个模块直接读写别的模块的表
- [ ] 模块之间的依赖是单向的，没有环
- [ ] 需要结果的地方用直接调用，只是通知的地方用事件
- [ ] 事件有登记（发件箱），失败的可以重发，不会悄悄丢掉
- [ ] `shared` / `common` 里没有业务规则
- [ ] 边界检查（Spring Modulith、ArchUnit、import-linter）已经在 CI 里跑

---

## 练习

**练习 1**：下面这些需求，你会用「直接调用」还是「事件」？

- (a) 下单时要检查用户是否被风控拉黑，被拉黑就不能下单
- (b) 下单成功后给用户加积分
- (c) 下单成功后通知仓库准备发货
- (d) 下单时要用优惠券，优惠券无效就不能下单

<details>
<summary>参考答案</summary>

- (a) **直接调用**。需要结果，而且风控拒绝了下单就必须失败。
- (b) **事件**。积分晚几秒加没关系，积分服务挂了也不该影响下单。以后加「成长值」「勋章」也只是多一个订阅者。
- (c) **事件**。同理，下单不需要等仓库回复。
- (d) **直接调用**。优惠券有没有效决定了能不能下单、付多少钱。而且「核销优惠券」最好和下单在同一个本地事务里，这正是模块化单体相比微服务的优势。

</details>

**练习 2**：你的同事在订单模块里写了这样一段代码，为了在订单列表里显示商品图片：

```java
jdbc.query("SELECT o.*, p.image_url FROM orders_order o JOIN catalog_product p ON ...")
```

这违反了哪条规矩？有哪几种改法？各有什么代价？

<details>
<summary>参考答案</summary>

违反了「不读写别人的表」：订单模块直接 JOIN 了商品模块的表。以后商品模块改表结构，订单列表就会悄悄坏掉，`verify()` 还查不出来（它只检查代码依赖，不检查 SQL）。

改法：

1. **通过公开接口批量查**：先查出订单，收集商品 id，调 `CatalogApi.findProducts(ids)` 一次拿回图片。代价是多一次查询，但都在进程内，很快。
2. **下单时冗余快照**：订单行里存下当时的商品名、图片。代价是商品改图后，老订单还显示旧图（很多电商就是这么设计的，因为订单本来就该记录「当时的样子」）。
3. **专门的查询模型**：如果这类跨模块展示很多，可以单独做一个只读的查询视图，通过订阅事件来更新。这就是 2.8 节 CQRS 的思路，代价是复杂度更高。

</details>

**练习 3**：在本节的 Python 代码里，`shop/catalog/_internal.py` 加上了 `from shop.order import OrderPlaced`。`lint-imports` 报错了。请解释为什么商品目录不应该依赖订单，如果商品目录确实想知道「哪些商品卖得好」，应该怎么做？

<details>
<summary>参考答案</summary>

依赖方向是 `order → catalog`：订单需要商品信息。如果商品目录也依赖订单，就形成了环，两个模块从此只能一起改、一起拆。

想统计销量，有两种做法：

- 让 catalog **订阅** `OrderPlaced` 事件。注意，订阅事件也是一种依赖（要 import 事件类型），所以仍然是 `catalog → order`，还是成环。
- 更好的做法：新建一个 **report（报表）模块**，它在依赖图的上层，订阅 `OrderPlaced`，自己维护「商品销量」表。商品目录和订单都不知道它的存在。

这也说明：**事件的定义属于发布者**，订阅者依赖发布者。划模块时要顺着这个方向安排。

</details>

**练习 4**：动手题。在本节代码里新增一个 `points`（积分）模块：订阅 `OrderPlaced`，每消费 10 元积 1 分，提供 `GET /points/{userId}` 查询。完成后：

1. 订单模块的代码需要改吗？
2. 跑一下 `mvn test` 或 `lint-imports`，在 import-linter 的 `layers` 契约里，`shop.points` 应该放在哪一层？

<details>
<summary>参考答案</summary>

1. **不需要改**订单模块的任何代码。这就是事件的好处：新增接收方，发布方无感。
2. 和 `shop.notification` 放在同一行：`shop.admin | shop.notification | shop.points`。它依赖 `shop.order`（为了 `OrderPlaced`），所以必须在 order 上面；它和通知模块互不相干，所以用 `|` 表示互相独立。Java 版不用改任何配置，Spring Modulith 会自动把 `com.example.shop.points` 识别成新模块并检查它。

</details>

---

**上一节**：[2.2 分层架构：前台、后厨、仓库各管一摊](./02-layered.md)　｜　**下一节**：[2.4 六边形架构 / 整洁架构：让业务核心不依赖任何工具](./04-hexagonal-clean.md)
