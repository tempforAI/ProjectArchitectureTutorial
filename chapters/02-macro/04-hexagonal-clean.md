# 2.4 六边形架构 / 整洁架构：让业务核心不依赖任何工具

> 📺 配套视频：[videos/ch02-04-hexagonal-clean.mp4](../../videos/ch02-04-hexagonal-clean.mp4) ｜ 💻 代码：[code/02-macro/hexagonal](../../code/02-macro/hexagonal/)

学完这一节，你应该能回答：

1. 分层架构里「业务层依赖数据访问层」有什么问题？
2. 什么是**端口**、什么是**适配器**？入站和出站有什么区别？
3. **依赖倒置**到底倒置了什么？为什么说依赖要「从外往里」？
4. 六边形架构、洋葱架构、整洁架构是什么关系？
5. 怎么做到「换数据库，业务代码一行不改」？怎么用工具守住这条规矩？
6. **什么时候值得用，什么时候是过度设计**？

---

## 2.4.1 先打个比方：厨艺不该绑死在一口锅上

餐厅开成了连锁店。老板发现一个问题：总店的招牌菜，换到分店就做不出原来的味道。

一查原因，总店的菜谱是这么写的：

> 「用 3 号灶台那口美的电磁炉，开到 7 档，从 B 冰箱第二层拿五花肉……」

菜谱和**具体的设备**绑死了。分店灶台不一样，冰箱也不一样，菜谱就没法用。

好的菜谱应该这么写：

> 「大火（约 220 度），五花肉 300 克，煸到出油……」

它只描述**需要什么**（大火、300 克五花肉），不关心**用什么设备提供**。至于火是燃气灶还是电磁炉提供，肉是自家仓库还是供应商送来，那是每家店自己接上去的事。

再看点单：顾客可以在前台点、在外卖平台点、打电话点。不管从哪来，进了厨房都变成同一张**标准点菜单**，厨师按菜谱做。

这就是**六边形架构**（也叫**端口与适配器**）的思路：

| 比喻 | 软件里 |
| --- | --- |
| 菜谱和厨艺 | **业务核心**：领域对象 + 用例（下单规则、满 300 减 30） |
| 标准点菜单 | **入站端口**：系统「能做什么」，比如 `PlaceOrderUseCase` |
| 前台、外卖平台、电话 | **入站适配器**：HTTP 控制器、命令行、消息监听器、测试 |
| 「需要大火、需要 300 克肉」 | **出站端口**：业务「需要外界提供什么」，比如 `OrderRepository` |
| 燃气灶、电磁炉、仓库、供应商 | **出站适配器**：MySQL、内存、Redis、短信平台 |
| 店长决定这家店用哪些设备 | **组装根**：启动时决定每个端口插哪个适配器 |

---

## 2.4.2 痛点：分层架构里，业务被数据库「绑架」了

回顾 2.2 的分层架构，依赖方向是这样的：

```
Controller  →  Service  →  Repository  →  数据库
                （业务）      （SQL）
```

看起来很合理。但仔细想想：**业务层依赖数据访问层**，意味着最重要的业务代码，反而依赖最容易变的技术细节。

实际项目里，你会遇到这些麻烦：

- **测业务规则，得先起数据库**。想测一下「库存不足要整单回滚」，结果测试要连 MySQL、要准备测试数据，一个测试跑好几秒，大家就不写了。
- **换技术，业务代码跟着改**。从 MyBatis 换到 JPA，Service 里一堆 `Mapper` 调用要改；从 MySQL 换到 MongoDB，事务写法全变。
- **框架渗进业务**。业务类上贴满了 `@Transactional`、`@Entity`、`@Cacheable`，领域对象为了迎合 ORM，必须有无参构造器、必须有 setter。
- **入口一多就乱**。同一个下单逻辑，HTTP 要用、消息队列要用、管理后台批量导入也要用，结果三个地方各复制一份。

核心问题只有一个：**依赖的方向错了**。业务规则是系统里最稳定、最值钱的部分，它不该依赖数据库、框架这些「可以换的工具」。

---

## 2.4.3 六边形架构到底是什么

### 一张图

```mermaid
flowchart LR
    subgraph 入站适配器
        W[Web 控制器]
        CLI[命令行 / 定时任务]
        T[测试]
    end
    subgraph 业务核心
        IN([入站端口<br/>PlaceOrderUseCase])
        UC[用例<br/>PlaceOrderService]
        D[领域对象<br/>Order 满 300 减 30]
        OUT([出站端口<br/>OrderRepository<br/>Notifier])
    end
    subgraph 出站适配器
        MEM[内存]
        DB[(MySQL / H2 / SQLite)]
        SMS[短信平台]
    end
    W --> IN
    CLI --> IN
    T --> IN
    IN --> UC --> D
    UC --> OUT
    MEM -. 实现 .-> OUT
    DB -. 实现 .-> OUT
    SMS -. 实现 .-> OUT
```

为什么叫「六边形」？提出者 Alistair Cockburn 画图时用了六边形，只是为了让每条边都有地方放一个端口。**边的数量没有任何含义**，你画成圆也行。

### 五个名词

| 名词 | 是什么 | 本例 |
| --- | --- | --- |
| 入站端口（Driving Port） | 业务核心对外提供的能力，一个接口 | `PlaceOrderUseCase`、`ShopQueries` |
| 入站适配器（Driving Adapter） | 把外部请求翻译成对入站端口的调用 | `OrderController`（HTTP）、测试 |
| 出站端口（Driven Port） | 业务核心需要外界提供的能力，一个接口，**由核心定义** | `ProductRepository`、`StockRepository`、`OrderRepository`、`Notifier`、`Transactions` |
| 出站适配器（Driven Adapter） | 出站端口的具体实现 | `InMemory*`、`Jdbc*`、`Sqlite*`、`ConsoleSmsNotifier` |
| 组装根（Composition Root） | 启动时把适配器插到端口上 | Java 的 `ShopConfig`，Python 的 `main.py` |

### 依赖倒置：倒置了什么？

分层架构里：

```
OrderService  ──依赖──▶  JdbcOrderRepository（具体的类，属于数据访问层）
```

六边形架构里：

```
PlaceOrderService ──依赖──▶ OrderRepository（接口，属于业务核心）
                                  ▲
JdbcOrderRepository ──实现────────┘（属于适配器）
```

运行时，调用还是「业务 → 数据库」；但**源代码的依赖方向**反过来了：数据库适配器依赖业务核心定义的接口，而业务核心谁也不依赖。这就是**依赖倒置原则**（SOLID 里的 D）。

关键细节：**接口由谁定义、放在哪里**。`OrderRepository` 放在业务核心的 `port/out` 包里，用业务的语言命名（「保存订单」「按 id 找订单」），而不是 `JdbcHelper.executeUpdate()` 这种技术语言。

### 唯一的规则：依赖从外往里

> **外圈可以依赖内圈；内圈绝不能依赖外圈。**

- 领域对象只用语言标准库；
- 用例只依赖领域和端口；
- 适配器依赖端口和领域，也可以依赖框架、驱动；
- 适配器之间互不依赖；
- 只有组装根认识所有人。

---

## 2.4.4 完整例子：把下单改成六边形

需求还是那个：下单 → 查商品 → 扣库存（不够就整单回滚）→ 满 300 减 30 → 保存订单 → 发短信。

这次多了两个要求：

1. 业务规则要能在**不启动任何服务器、不连数据库**的情况下测试；
2. 开发期先用内存存储，上线前换成数据库，**换的时候业务代码一行不改**。

### 第 1 步：先找端口

问两个问题：

- **外界要我们做什么？** 下单、查商品、查订单 → 入站端口 `PlaceOrderUseCase`、`ShopQueries`。
- **我们要外界提供什么？** 商品数据、库存数据、存订单、发短信、事务 → 出站端口 `ProductRepository`、`StockRepository`、`OrderRepository`、`Notifier`、`Transactions`。

「事务」也是一个端口，这一点很多人想不到。「扣库存和写订单要一起成功」是**业务要求**，所以事务边界由核心来定；但「怎么实现事务」（数据库事务、内存加锁）是**技术细节**，交给适配器。这样业务核心就不需要 `@Transactional`，也就不依赖 Spring。

### 第 2 步：领域对象，只用标准库

```java
// domain/Order.java：没有 @Entity，没有 Spring，没有 SQL
public record Order(Long id, String userId, List<OrderLine> lines,
                    int amount, int discount, int total, String status) {

    public static Order place(String userId, List<OrderLine> lines) {
        if (lines == null || lines.isEmpty()) {
            throw new DomainException(DomainException.Kind.INVALID, "购物车是空的");
        }
        int amount = lines.stream().mapToInt(OrderLine::subtotal).sum();
        int discount = amount >= THRESHOLD ? DISCOUNT : 0;     // 满 300 减 30
        return new Order(null, userId, List.copyOf(lines), amount, discount, amount - discount, "CREATED");
    }
}
```

满减规则从 Service 搬进了领域对象。不管从哪个入口下单，规则只有这一份。

### 第 3 步：出站端口，用业务的语言

```java
// application/port/out/StockRepository.java
/** 出站端口：库存。只管存取，「够不够」由业务核心判断 */
public interface StockRepository {
    int quantityOf(long productId);
    void save(long productId, int quantity);
}

// application/port/out/Transactions.java
public interface Transactions {
    <T> T inTransaction(Supplier<T> work);
}
```

Python 用 `typing.Protocol` 定义端口，适配器不用继承，只要方法对得上就行：

```python
# shop/application/ports.py
class StockRepository(Protocol):
    """只管存取，「够不够」由业务核心判断"""
    def quantity_of(self, product_id: int) -> int: ...
    def save(self, product_id: int, quantity: int) -> None: ...
```

### 第 4 步：用例，只认端口

```java
// application/PlaceOrderService.java：注意，没有任何 Spring 注解
public class PlaceOrderService implements PlaceOrderUseCase {
    // 构造函数接收五个端口（接口），不知道背后是谁

    @Override
    public Order placeOrder(String userId, List<Item> items) {
        Order saved = tx.inTransaction(() -> {
            List<OrderLine> lines = new ArrayList<>();
            for (Item item : items) {
                Product p = products.findById(item.productId()).orElseThrow(...);
                int left = stock.quantityOf(p.id());
                if (left < item.quantity()) {   // 够不够，是业务判断，放在核心里
                    throw new DomainException(CONFLICT, "库存不足：" + p.name() + " 只剩 " + left + " 件");
                }
                stock.save(p.id(), left - item.quantity());
                lines.add(new OrderLine(p.id(), p.name(), p.price(), item.quantity()));
            }
            return orders.save(Order.place(userId, lines));
        });
        notifier.orderPlaced(saved);   // 事务提交以后再通知
        return saved;
    }
}
```

### 第 5 步：写两套出站适配器

内存版（Java 的 `InMemory*`、Python 的 `memory.py`）：数据放在 Map 里，事务用「加锁 + 快照，出错就恢复快照」来模拟。

数据库版（Java 的 `Jdbc*` 用 H2 文件库，Python 的 `sqlite.py` 用 SQLite 文件）：

```java
// adapter/out/jdbc/JdbcStockRepository.java
public class JdbcStockRepository implements StockRepository {
    @Override
    public int quantityOf(long productId) {
        // FOR UPDATE：在事务里锁住这一行，避免两个人同时扣同一份库存
        return db.jdbc.query("SELECT quantity FROM stock WHERE product_id = ? FOR UPDATE",
                (rs, i) -> rs.getInt(1), productId).stream().findFirst().orElse(0);
    }
}
```

`JdbcTemplate`、`TransactionTemplate`、`sqlite3` 只出现在适配器里。**技术细节被关在了外圈。**

### 第 6 步：组装根，一个开关换存储

```java
// config/ShopConfig.java：整个应用里唯一同时认识端口和适配器的地方
@Bean
Adapters adapters(@Value("${shop.storage}") String storage, ObjectProvider<DataSource> dataSource) {
    if ("db".equals(storage)) {
        JdbcDatabase db = new JdbcDatabase(dataSource.getObject());
        return new Adapters("db", new JdbcProductRepository(db), new JdbcStockRepository(db),
                new JdbcOrderRepository(db), db, db::reset);
    }
    InMemoryDatabase db = new InMemoryDatabase();
    return new Adapters("memory", new InMemoryProductRepository(db), ...);
}

@Bean
PlaceOrderUseCase placeOrderUseCase(Adapters a) {
    return new PlaceOrderService(a.products(), a.stock(), a.orders(), new ConsoleSmsNotifier(), a.tx());
}
```

Python 的 `main.py` 也是同样几行：读环境变量 `STORAGE`，决定 new 哪一组适配器。

### 第 7 步：跑起来，换一次适配器

```bash
cd code/02-macro/hexagonal/java
STORAGE=memory mvn spring-boot:run      # 或 STORAGE=db
python ../scripts/demo.py http://localhost:8080
```

两种存储的输出，**除了第一行，一字不差**：

```
当前插上的存储适配器：db（订单仓储实现类：JdbcOrderRepository）

1) 正常下单：Web 适配器 → 下单用例 → 出站端口 → 存储适配器
HTTP 200：订单 1，原价 598，优惠 30，应付 568

2) 库存不足：业务核心判断「不够」，事务端口负责回滚
HTTP 409：库存不足：显示器 只剩 2 件
库存（鼠标已回滚）： 机械键盘=8，无线鼠标=5，显示器=2

3) 参数错误 / 找不到：业务异常由 Web 适配器翻译成状态码
HTTP 400：购物车是空的
HTTP 404：商品不存在：99
查询订单 1：HTTP 200，用户 u1，应付 568
```

那区别在哪？**重启一下**，再查订单 1：

```
数据库适配器：查询订单 1：HTTP 200，用户 u1，应付 568
内存适配器：  查询订单 1：HTTP 404，订单不存在：1
```

对外的**业务行为**由核心决定，**存储的特性**（能不能持久化）由适配器决定。两件事被干净地分开了。

### 第 8 步：同一组测试，插两种适配器各跑一遍

这是六边形架构最实在的收益。用参数化测试，把同一组用例测试分别接到内存和数据库适配器上：

```python
# tests/test_place_order.py
@pytest.fixture(params=[make_memory, make_sqlite], ids=["内存适配器", "SQLite 适配器"])
def shop(request):
    db, products, stock, orders = request.param()
    sms = RecordingNotifier()          # 测试用的通知适配器：不发短信，只记下来
    return PlaceOrderService(products, stock, orders, sms, tx=db), stock, orders, sms

def test_库存不足_整单回滚_不发通知(shop):
    service, stock, orders, sms = shop
    with pytest.raises(DomainError):
        service.place_order("u2", [Item(2, 1), Item(3, 5)])
    assert stock.quantity_of(2) == 5    # 鼠标扣过 1 件，但被回滚了
    assert sms.sent == []
```

```
9 passed in 0.04s
```

40 毫秒跑完 9 个测试，没有启动 FastAPI，没有启动 Spring。Java 版同样是参数化测试（`@ParameterizedTest` + `@MethodSource`），在内存和 H2 上各跑一遍。

注意那个 `RecordingNotifier`：测试本身也是一个**入站适配器**，它还顺手提供了一个假的**出站适配器**。这在分层架构里要靠 Mockito 之类的工具来模拟，在六边形里只是「再写一个适配器」。

### 第 9 步：让规矩自动生效

**Java：ArchUnit 自带洋葱架构规则**

```java
@ArchTest
static final ArchRule 依赖只能从外往里 = onionArchitecture()
        .domainModels("..domain..")
        .applicationServices("..application..")
        .adapter("web", "..adapter.in.web..")
        .adapter("memory", "..adapter.out.memory..")
        .adapter("jdbc", "..adapter.out.jdbc..")
        .adapter("sms", "..adapter.out.sms..")
        .withOptionalLayers(true)
        .ignoreDependency(resideInAPackage("..config.."), alwaysTrue());   // 组装根例外

@ArchTest
static final ArchRule 业务核心不依赖框架 = noClasses()
        .that().resideInAnyPackage("..domain..", "..application..")
        .should().dependOnClassesThat().resideInAnyPackage("org.springframework..", "java.sql..", ...);
```

故意在 `PlaceOrderService` 上加个 `@Transactional`，测试立刻失败：

```
Method <...PlaceOrderService.placeOrder(...)> is annotated with
<org.springframework.transaction.annotation.Transactional> in (PlaceOrderService.java:0)
[ERROR] Tests run: 11, Failures: 1
```

**Python：import-linter 三份契约**

```ini
[importlinter:contract:onion]
name = 依赖只能从外往里：main → adapters → application → domain
type = layers
layers =
    shop.main
    shop.adapters
    shop.application
    shop.domain

[importlinter:contract:adapters]
name = 适配器之间互不依赖
type = independence
modules =
    shop.adapters.web
    shop.adapters.memory
    shop.adapters.sqlite
    shop.adapters.sms

[importlinter:contract:core-no-framework]
name = 业务核心不依赖 Web 框架和数据库驱动
type = forbidden
source_modules =
    shop.domain
    shop.application
forbidden_modules =
    fastapi
    starlette
    pydantic
    sqlite3
```

---

## 2.4.5 六边形、洋葱、整洁架构：一家人

这三个名字经常一起出现，它们的核心思想是同一个：**业务在中间，依赖从外往里**。

| 名字 | 提出者 | 年份 | 侧重点 |
| --- | --- | --- | --- |
| 六边形架构（端口与适配器） | Alistair Cockburn | 2005 | 内外之分：端口、适配器；驱动方和被驱动方 |
| 洋葱架构 | Jeffrey Palermo | 2008 | 一圈一圈：领域模型、领域服务、应用服务、基础设施 |
| 整洁架构 | Robert C. Martin | 2012 | 四个同心圆 + 依赖规则，把前两者统一起来 |

整洁架构的四个圈，和本例代码的对应：

| 整洁架构的圈（从内到外） | 本例 |
| --- | --- |
| 实体（Entities） | `domain`：`Order`、`OrderLine`、`Product` |
| 用例（Use Cases） | `application`：`PlaceOrderService` + 端口接口 |
| 接口适配器（Interface Adapters） | `adapter`：控制器、仓储实现 |
| 框架与驱动（Frameworks & Drivers） | Spring、FastAPI、H2、SQLite 本身 |

所以别纠结「我到底用的是哪一个」。记住那条依赖规则，名字随便叫。

---

## 2.4.6 好处和代价

| 好处 | 说明 |
| --- | --- |
| 业务规则可以飞快地测 | 不起服务器、不连数据库，毫秒级 |
| 技术可以换 | 换数据库、换 ORM、换短信平台，只写新适配器 |
| 入口可以加 | HTTP、消息、命令行、gRPC 都只是新的入站适配器 |
| 业务代码干净 | 没有框架注解，读起来就是业务本身 |
| 推迟技术决策 | 先用内存适配器把业务跑通，晚点再决定用 MySQL 还是 MongoDB |

| 代价 | 说明 |
| --- | --- |
| 代码和文件变多 | 每个端口一个接口，每种技术一组适配器；本例 Java 版比 2.2 多了一倍文件 |
| 要写映射代码 | 领域对象和表、领域对象和 JSON 之间都要转换 |
| 用不上框架的一些便利 | 比如不能在领域对象上直接用 JPA 的懒加载 |
| 新人上手要时间 | 要理解端口、适配器、依赖倒置 |
| 简单增删改查里纯属负担 | 业务规则没几条，却多了一堆接口 |

---

## 2.4.7 什么时候选六边形

### 适合的信号

| 信号 | 说明 |
| --- | --- |
| 业务规则多、变化快 | 计价、风控、优惠、库存分配，值得被单独保护和测试 |
| 有多个入口 | 同一套逻辑被 HTTP、消息队列、批处理同时调用 |
| 外部依赖可能换 | 短信平台、支付渠道、存储方案还没定，或者经常换 |
| 需要大量快速测试 | 业务分支多，每次跑测试都连数据库受不了 |
| 系统要活很多年 | 框架会升级换代，业务规则要比框架活得久 |
| 用了 DDD（第 3 章） | 六边形是 DDD 最常见的落地结构 |

### 不适合的信号

| 信号 | 往哪走 |
| --- | --- |
| 主要是增删改查，几乎没有业务规则 | 2.2 分层就够了，甚至可以 Controller 直接调 Repository |
| 小工具、一次性脚本、原型 | 怎么快怎么来 |
| 团队对接口抽象很陌生，项目又很赶 | 先分层，在最复杂的模块里试点 |
| 强依赖某个框架的特性（比如重度使用 JPA 的级联和懒加载） | 硬把它隔离出去，代价可能大于收益 |

### 决策树

```mermaid
flowchart TD
    A[一个模块内部怎么组织?] --> B{主要是增删改查<br/>业务规则很少?}
    B -- 是 --> L[2.2 分层就够了]
    B -- 否 --> C{业务规则复杂、常变<br/>或者有多个入口?}
    C -- 否 --> L2[分层 + 把规则放进领域对象<br/>先不引入端口]
    C -- 是 --> D{外部依赖会换<br/>或者测试被数据库拖慢?}
    D -- 是 --> H[六边形 / 整洁架构<br/>本节]
    D -- 否 --> H2[轻量六边形<br/>只给最关键的依赖定义端口]
```

一个实用的折中：**不必全系统统一**。在 2.3 的模块化单体里，订单、计价这种复杂模块用六边形，商品目录这种增删改查模块用简单分层，完全没问题。

---

## 2.4.8 和相邻架构怎么取舍

| 对比 | 分层（2.2） | 模块化单体（2.3） | 六边形 / 整洁（本节） |
| --- | --- | --- | --- |
| 切的方向 | 横切：技术职责 | 纵切：业务模块 | 由内而外：核心与外界 |
| 业务依赖数据库吗 | 依赖（Service → Repository 实现） | 看模块内部怎么写 | **不依赖**（数据库依赖业务定义的接口） |
| 业务能脱离数据库测试吗 | 一般不能 | 看模块内部 | 能 |
| 解决的主要问题 | 代码按职责放 | 业务之间的边界 | 业务和技术之间的边界 |
| 代码量 | 少 | 中 | 多 |
| 关系 | 起点 | 常和六边形组合 | 常用在复杂模块内部 |

一句话：**分层管职责，模块化管业务和业务之间，六边形管业务和技术之间。**它们是三把不同方向的刀，经常一起用。

和后面章节的关系：

- 第 3 章 DDD 会讲「领域对象该怎么设计」，六边形是它的外壳；
- 2.7 事件驱动里，消息监听器就是一个入站适配器，消息发布器就是一个出站适配器；
- 2.6 微服务里，每个服务内部仍然可以是六边形。

---

## 2.4.9 相关的框架和工具

| 用途 | Java | Python | 说明 |
| --- | --- | --- | --- |
| 检查依赖方向 | **ArchUnit**（`onionArchitecture()`、`layeredArchitecture()`） | **import-linter**（`layers`、`independence`、`forbidden`） | 放进 CI |
| 标注架构角色 | **jMolecules**（`@Port`、`@Adapter` 等注解，可配合 ArchUnit 验证） | 约定目录名 | 让代码自己说明它是哪一圈 |
| 定义端口 | `interface` | `typing.Protocol`、`abc.ABC` | Protocol 不需要继承，更轻 |
| 组装（依赖注入） | Spring 的 `@Configuration` + `@Bean` | 手写组装根、dependency-injector、FastAPI 的 `Depends` | 只在组装根里出现 |
| 测试出站适配器 | **Testcontainers**（用真 MySQL 测 Jdbc 适配器）、H2 | Testcontainers for Python、SQLite | 核心用内存适配器测，适配器用真数据库测 |
| 模块 + 六边形 | Spring Modulith（模块之间）+ ArchUnit（模块内部） | import-linter 两层契约 | 见 2.3 |
| 项目模板 | 各种 Clean Architecture 模板（Java、.NET 社区都很多） | 同左 | 参考目录结构，别照搬全部 |

---

## 2.4.10 常见误区

**误区一：「六边形就是多建几个接口」**

接口只是手段。关键是**接口由谁定义、放在哪、用什么语言命名**。如果 `OrderRepository` 接口放在 `infrastructure` 包里，方法叫 `executeQuery(String sql)`，那它只是给 JDBC 套了个壳，依赖方向一点没变。

**误区二：「每个类都要配一个接口」**

只有**跨越核心边界**的地方才需要端口。领域对象之间、用例内部的辅助类，直接用具体类就好。`OrderLine` 不需要 `IOrderLine`。

**误区三：「用了六边形，就要把数据库换来换去」**

大多数项目一辈子不会换数据库。六边形真正的日常收益是**测试快**和**业务代码干净**。「能换」是副产品，不是目标。

**误区四：「领域对象直接加 `@Entity`，省得写映射」**

这就让领域依赖了 JPA。小项目里可以接受（这是一种有意识的妥协），但要清楚你放弃了什么：领域对象的形状被 ORM 绑住了。本例选择在适配器里手写转换，代价是多几行代码。

**误区五：「用例里可以写 `@Transactional`，反正都是 Spring」**

这就是本例 ArchUnit 拦下的那个违规。事务边界确实属于业务，但用框架注解表达它，就让核心依赖了框架。用一个 `Transactions` 端口来表达，或者在入站适配器那一层开启事务，都比把注解贴在核心里强。（很多团队会选择在这里妥协，那也没问题，但最好是讨论过的决定，而不是顺手。）

**误区六：「适配器之间可以互相调用，反正都在外圈」**

Web 适配器直接调数据库适配器，就绕过了业务核心，业务规则形同虚设。适配器之间应该互不认识，只通过核心打交道。

---

## 2.4.11 检查清单

- [ ] 领域对象只依赖语言标准库，没有框架注解
- [ ] 用例只依赖领域和端口接口，没有 `import` 任何框架、驱动
- [ ] 出站端口放在核心里，用业务语言命名
- [ ] 业务判断（够不够、能不能、算多少）都在核心里，适配器只管翻译和存取
- [ ] 适配器之间互不依赖
- [ ] 只有组装根同时认识端口和适配器
- [ ] 核心的测试不需要启动 Web 服务器，也不需要真数据库
- [ ] 出站适配器有自己的测试（最好用真数据库，比如 Testcontainers）
- [ ] 依赖方向有工具检查（ArchUnit、import-linter），并且在 CI 里跑
- [ ] 只在规则复杂的模块用六边形，增删改查模块没有被强行套上

---

## 练习

**练习 1**：下面这些代码，应该放在核心（领域 / 用例）还是适配器里？

- (a) 「VIP 用户满 200 就减 30」
- (b) 把 `Order` 转换成 JSON
- (c) 调用阿里云短信接口
- (d) 「同一个用户 1 分钟内最多下 3 单」
- (e) 把 `DomainException.Kind.CONFLICT` 翻译成 HTTP 409

<details>
<summary>参考答案</summary>

- (a) **核心**（领域对象 `Order` 或一个计价领域服务）。这是业务规则。
- (b) **入站适配器**（Web 层的 DTO 转换）。JSON 是 HTTP 的事。
- (c) **出站适配器**（实现 `Notifier` 端口）。核心只说「通知用户订单已创建」。
- (d) **核心**里判断（用例里），但「查最近 1 分钟下了几单」的数据需要一个出站端口来提供，比如 `OrderRepository.countRecentOrders(userId, since)`，用 Redis 还是数据库实现，由适配器决定。
- (e) **入站适配器**。换成命令行适配器，同一个异常可能翻译成退出码 2。

</details>

**练习 2**：产品经理说，除了 HTTP，还要支持「运营上传一个 CSV 文件，批量给用户下单」。在本节的代码里，你需要改哪些地方、新增哪些东西？

<details>
<summary>参考答案</summary>

只需要**新增一个入站适配器**，比如 `adapter/in/csv/CsvOrderImporter`（Python 是 `shop/adapters/csv_import.py`）：读 CSV 的每一行，转换成 `PlaceOrderUseCase.Item`，调用 `placeOrder()`，把成功和失败记下来。

不需要改：领域对象、用例、所有出站适配器、Web 适配器。

可能需要改：组装根（把新适配器注册进去）、import-linter 的 `independence` 契约（加上新模块）。

对比 2.1 的单体：下单逻辑写在 Controller 里，你可能会复制一份到导入代码里。

</details>

**练习 3**：同事说：「我们的 `OrderRepository` 接口有一个方法叫 `findByStatusAndCreatedAtBetweenOrderByIdDesc`，这是 Spring Data 生成的，很方便。」从六边形架构的角度，这有什么问题？

<details>
<summary>参考答案</summary>

两个问题：

1. 如果这个接口继承了 Spring Data 的 `JpaRepository`，那么核心里的端口就依赖了 Spring Data，依赖方向错了。
2. 方法名是**技术语言**（按某字段、某顺序查询），不是业务语言。业务真正想要的可能是「找出昨天待发货的订单」。

更好的做法：核心里定义 `List<Order> pendingShipmentsOn(LocalDate day)`；在适配器里写一个 Spring Data 接口，用它来实现这个端口。Spring Data 的便利留在外圈，核心保持干净。

</details>

**练习 4**：动手题。在本节代码里新增一个出站适配器 `FileSmsNotifier`：把短信内容追加写入 `sms.log` 文件，用环境变量 `SMS=file` 切换。完成后回答：PlaceOrderService 的测试需要改吗？ArchUnit / import-linter 的规则需要改吗？

<details>
<summary>参考答案</summary>

- 测试**不需要改**：测试用的是 `RecordingNotifier`，和你新写的适配器无关。如果想测 `FileSmsNotifier` 本身，单独给它写一个小测试（写临时文件，读出来比对）。
- Java 的 ArchUnit 规则：如果新适配器放在已有的 `adapter.out.sms` 包里，不用改；如果新建了包，要在 `onionArchitecture()` 里加一行 `.adapter("file-sms", "..adapter.out.filesms..")`。
- Python 的 import-linter：如果新建了 `shop/adapters/file_sms.py`，要加进 `independence` 契约的模块列表，否则它和别的适配器之间的依赖不会被检查。
- 组装根（`ShopConfig` / `main.py`）需要改：读 `SMS` 环境变量，决定 new 哪个 Notifier。这是**唯一**需要改的已有代码。

</details>

---

**上一节**：[2.3 模块化单体：一个厨房里分出独立的灶台](./03-modular-monolith.md)　｜　**下一节**：[2.5 SOA 与 ESB：大企业的「总调度台」](./05-soa-esb.md)
