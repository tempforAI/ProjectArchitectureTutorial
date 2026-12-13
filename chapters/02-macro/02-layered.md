# 2.2 分层架构：前台、后厨、仓库各管一摊

> 📺 配套视频：[videos/ch02-02-layered.mp4](../../videos/ch02-02-layered.mp4) ｜ 💻 代码：[code/02-macro/layered](../../code/02-macro/layered/)

学完这一节，你应该能回答：

1. 分层架构解决了 2.1 单体的什么问题？没解决什么问题？
2. 表现层、业务层、数据访问层，**每一层该放什么、不该放什么**？
3. 「严格分层」和「宽松分层」有什么区别？依赖方向为什么必须向下？
4. 怎么用 **ArchUnit**、**import-linter** 让分层规则自动生效，不靠自觉？
5. 分层的常见坑（污水池、贫血模型、胖 Service）是什么？
6. **什么时候选分层、什么时候别只靠分层**？它和模块化单体、六边形架构怎么取舍？

---

## 2.2.1 先打个比方：大一点的餐厅

2.1 节的小面馆生意越来越好，老板盘下了一家大一点的店，招了十几个人。这时候再「一个人从头做到尾」就不行了，于是老板把店分成了三个区域：

- **前台**：服务员负责招呼客人、记下点单、上菜、收钱。服务员**不进后厨**，不知道菜怎么做。
- **后厨**：厨师按菜谱做菜。厨师**不招呼客人**，也不管食材是从哪个供应商买的。
- **仓库**：仓库管理员负责食材入库、出库、盘点。仓库管理员**不懂菜谱**，你要多少给多少。

还有一条铁规矩：**只能一层一层往下找**。服务员要菜，找后厨；后厨要食材，找仓库。服务员不能自己溜进仓库拿一块肉，仓库管理员也不会跑到前台去招呼客人。

这样分工以后：

- 新来的服务员只要学会点单和上菜，不用懂做菜；
- 换一个更好的冷库，只有仓库管理员需要适应，前台完全不受影响；
- 想推出「外卖」业务，只要加一个「外卖接单员」（相当于另一种前台），后厨和仓库一点都不用改。

**分层架构，就是这家大餐厅的分工。**

| 大餐厅 | 分层架构 | 只负责 |
| --- | --- | --- |
| 前台服务员 | **表现层**（Controller / API） | 接收请求、返回响应，把 HTTP 翻译成业务调用 |
| 后厨厨师 | **业务层**（Service） | 业务规则：能不能下单、怎么算钱、要不要发通知 |
| 仓库管理员 | **数据访问层**（Repository / DAO） | 存数据、取数据，不做任何判断 |
| 菜单上的菜 | **领域对象**（Domain / Model） | 商品、订单这些各层都认识的「东西」 |
| 只能往下找 | **依赖方向向下** | 上层调下层，下层绝不调上层 |
| 加一个外卖接单员 | 加一种新的入口（定时任务、消息消费者、命令行） | 业务层不用改 |

---

## 2.2.2 痛点：2.1 的单体写着写着就乱了

回顾 2.1 的 `ShopController`：一个方法里，既有 HTTP（`@RequestBody`、状态码），又有业务规则（满 300 减 30），又有数据操作（直接改 `db.stock`）。

项目刚开始时，这很快、很直接。但几个月后，需求来了：

1. **「每天凌晨，给购物车里放了超过 3 天的用户自动下单」**（一个定时任务）。下单逻辑写在 Controller 里，和 HTTP 绑在一起，定时任务没法调用。只好**复制粘贴**一份。从此下单规则有了两份，改满减规则要记得改两个地方。
2. **「满减规则改成满 500 减 60」**。你得在一堆 HTTP 解析代码和 SQL 中间，找到那一行 `amount >= 300`。
3. **「数据库从内存换成 MySQL」**。所有直接写 `db.stock.put(...)` 的地方，散落在十几个 Controller 里，全要改。
4. **「给满减规则写个单元测试」**。规则在 Controller 里，想测它就得启动整个 Web 服务器、发 HTTP 请求。

这些问题的根源是同一个：**不同性质的代码搅在了一起**。HTTP 的事、业务的事、数据的事，没有分开。

分层架构的思路非常朴素：**按「技术职责」把代码切成几层，每层只干一类事。**

---

## 2.2.3 分层到底是什么

### 经典三层

```mermaid
flowchart TB
    Client[浏览器 / App / 定时任务] --> C
    subgraph APP[一个应用进程（仍然是单体）]
        C[表现层 Controller<br/>HTTP ⇄ 业务调用] --> S[业务层 Service<br/>下单规则 · 事务边界]
        S --> R[数据访问层 Repository<br/>SQL 读写]
        D[领域对象 Domain<br/>商品 · 订单]
        C -.用.-> D
        S -.用.-> D
        R -.用.-> D
    end
    R --> DB[(MySQL)]
```

注意框外面的字：**分层之后，它仍然是一个单体**。分层是「代码组织」维度的决定，不改变「部署」维度（回顾 2.1.8 节的三个维度）。

### 唯一的规则：依赖向下

> **上层可以依赖下层；下层绝不能依赖上层。**

「依赖」的意思是「用到了对方的代码」，比如 `import` 了它、调用了它的方法。

为什么必须向下？想象一下反过来：如果 Repository 调用了 Controller 的某个方法，那么你改 Controller（比如改一个 URL）就可能把数据访问层搞坏。下层是「地基」，上层是「楼」，楼可以随便装修，地基不能跟着楼动。

### 严格分层 vs 宽松分层

| | 严格分层（Closed Layers） | 宽松分层（Open Layers） |
| --- | --- | --- |
| 规则 | 每层只能调用**紧挨着的下一层** | 可以**跳层**调用更下面的层 |
| 例子 | Controller 只能调 Service，不能直接调 Repository | Controller 可以直接调 Repository 查个列表 |
| 好处 | 规则清楚，业务规则不会散落到 Controller | 简单查询不用写「原样转交」的 Service 方法 |
| 代价 | 有大量「污水池」方法（2.2.7 节） | 时间久了，业务逻辑会渗进 Controller |
| 建议 | **默认用严格分层**，对少数纯查询可以开例外，但要在团队里写清楚 | |

本节的代码用的是严格分层，并且用工具强制执行。

### 其他常见的分法

| 名字 | 层 | 常见于 |
| --- | --- | --- |
| 经典三层 | 表现层、业务层、数据访问层 | 绝大多数 Spring Boot / FastAPI 项目 |
| MVC | Model、View、Controller | Web 框架**表现层内部**的分法，不是整个系统的分层 |
| Django 的 MTV | Model、Template、View | Django 项目 |
| DDD 四层 | 用户接口层、应用层、领域层、基础设施层 | 业务复杂的项目（第 3 章 3.5 节） |

DDD 四层和经典三层的关键区别，是把「业务层」拆成了两层：**应用层**（编排一个用例的步骤：开事务、调领域对象、发通知）和**领域层**（真正的业务规则，比如「满 300 减 30」放在订单对象自己身上）。这一点在 2.4 节六边形架构里会看得更清楚。

---

## 2.2.4 完整例子：把 2.1 的下单改成分层

代码在 [code/02-macro/layered](../../code/02-macro/layered/)，功能和 2.1 完全一样，只是代码重新组织了。

### 第 1 步：目录结构

```
Java（com.example.layered）           Python（app）
├── controller/                       ├── api/            表现层
│   └── OrderController.java          │
├── service/                          ├── services/       业务层
│   ├── OrderService.java             │
│   ├── ProductService.java           │
│   └── NotificationService.java      │
├── repository/                       ├── repositories/   数据访问层
│   ├── ProductRepository.java        │
│   ├── StockRepository.java          │
│   ├── OrderRepository.java          │
│   └── TransactionRunner.java        │
└── domain/                           ├── domain/         领域对象
    ├── Product / Order / OrderLine   │
    └── BusinessException.java        └── main.py         组装各层（Python 没有 Spring，自己 new）
```

> 看到这个目录结构，新同事不用问人，就知道「满减规则」去哪找（service），「SQL」去哪找（repository）。这就是分层最直接的价值。

### 第 2 步：表现层只管 HTTP

**Java**（[OrderController.java](../../code/02-macro/layered/java/src/main/java/com/example/layered/controller/OrderController.java)）：

```java
@RestController
public class OrderController {
    /** HTTP 请求体（DTO）：它的形状由「前端怎么传」决定 */
    public record ItemDto(long productId, int quantity) {}
    public record PlaceOrderRequest(String userId, List<ItemDto> items) {}

    @PostMapping("/orders")
    public Order placeOrder(@RequestBody PlaceOrderRequest req) {
        // 1. 把 HTTP 请求翻译成业务层的参数
        List<OrderService.Item> items = req.items().stream()
                .map(i -> new OrderService.Item(i.productId(), i.quantity())).toList();
        // 2. 调用业务层（这里没有一行业务规则）
        return orderService.placeOrder(req.userId(), items);
    }

    /** 3. 把业务错误翻译成 HTTP 状态码：这是表现层的职责 */
    @ExceptionHandler(BusinessException.class)
    public ResponseEntity<Map<String, String>> onBusinessError(BusinessException e) {
        HttpStatus status = switch (e.kind()) {
            case NOT_FOUND -> HttpStatus.NOT_FOUND;
            case INVALID -> HttpStatus.BAD_REQUEST;
            case CONFLICT -> HttpStatus.CONFLICT;
        };
        return ResponseEntity.status(status).body(Map.of("error", e.getMessage()));
    }
}
```

两个值得注意的细节：

- **请求体 `PlaceOrderRequest` 和业务参数 `OrderService.Item` 是两个类**。这看起来是重复，但它们变化的原因不同：前端改了字段名，只改 DTO；业务规则变了，只改 Service 的参数。这种对象叫 **DTO**（Data Transfer Object，数据传输对象），专门用来在层与层、系统与系统之间搬运数据。
- **业务层抛出的异常不带 HTTP 状态码**，只说「这是一个冲突类的错误」。翻译成 409 是表现层的事。因为同一个业务方法，被定时任务调用时根本没有「HTTP 状态码」这回事。

### 第 3 步：业务层只管规则

**Python**（[services/\_\_init\_\_.py](../../code/02-macro/layered/python/app/services/__init__.py)）：

```python
def calc_discount(amount: int) -> int:
    """满 300 减 30。单独抽出来，方便单元测试"""
    return DISCOUNT_AMOUNT if amount >= DISCOUNT_THRESHOLD else 0


class OrderService:
    def __init__(self, products, stock, orders, tx, notifications):   # 依赖由外面传进来
        ...

    def place_order(self, user_id: str, items: list[Item]) -> Order:
        if not items:
            raise BusinessError(BusinessError.INVALID, "购物车是空的")
        with self._tx.transaction():                      # 事务边界定在业务层
            lines = []
            for item in items:
                p = self._products.find_by_id(item.product_id)
                if p is None:
                    raise BusinessError(BusinessError.NOT_FOUND, f"商品不存在：{item.product_id}")
                left = self._stock.find_quantity(p.id)
                if left < item.quantity:                  # 「够不够」是业务判断，写在这里
                    raise BusinessError(BusinessError.CONFLICT, f"库存不足：{p.name} 只剩 {left} 件")
                self._stock.update_quantity(p.id, left - item.quantity)
                lines.append(OrderLine(p.id, p.name, p.price, item.quantity))
            amount = sum(line.subtotal for line in lines)
            order = self._orders.insert(user_id, lines, amount, calc_discount(amount))
            self._notifications.send_sms(user_id, f"您的订单 {order.id} 已创建")
            return order
```

这一层的特点：**不 import 任何 Web 框架**（没有 fastapi、没有 `@RequestBody`），**不写任何 SQL**（只调用 repository 的方法）。

**事务为什么定在业务层？** 因为「哪些操作必须一起成功或一起失败」是业务决定的：扣库存和写订单必须在一个事务里，这是下单这个业务的要求，不是哪一张表的要求。Spring 项目里，就是在 Service 方法上加 `@Transactional`。

### 第 4 步：数据访问层只管存取

```java
@Repository
public class StockRepository {
    public int findQuantity(long productId) { ... }                 // SELECT quantity FROM stock ...
    public void updateQuantity(long productId, int quantity) { ... } // UPDATE stock SET quantity = ...
}
```

注意 `StockRepository` **不判断库存够不够**，你让它改成几，它就改成几。真实项目里，这一层通常是 Spring Data JPA 的接口（`interface StockRepository extends JpaRepository<Stock, Long>`）、MyBatis 的 Mapper，或者 SQLAlchemy 的查询。

### 第 5 步：跑起来，看请求怎么穿过各层

```bash
cd code/02-macro/layered/python && uvicorn app.main:app --port 8000
python ../scripts/demo.py                 # 另开一个终端
```

服务端控制台打印出了一次下单穿过各层的完整路径（缩进表示层次）：

```
[controller] POST /orders 收到请求
  [service] 开始下单，用户 u1
  [repository] SELECT * FROM product WHERE id = 1
  [repository] UPDATE stock SET quantity = 8 WHERE product_id = 1
  [repository] INSERT INTO orders (id, user_id, total) VALUES (1, 'u1', 568)
  [service] 发短信给 u1
[controller] 返回 200，订单 1
```

库存不足时，错误从业务层抛出，由表现层翻译成 409：

```
[controller] POST /orders 收到请求
  [service] 开始下单，用户 u2
  [repository] SELECT * FROM product WHERE id = 2
  [repository] UPDATE stock SET quantity = 4 WHERE product_id = 2
  [repository] SELECT * FROM product WHERE id = 3
  [repository] ROLLBACK
[controller] 返回 409：库存不足：显示器 只剩 2 件
```

### 第 6 步：业务层可以脱离 HTTP 单独测试

分层带来的第一个实实在在的好处：**测业务规则不用启动服务器**。

```java
class OrderServiceTest {
    @Test
    void 库存不足时整单回滚() {
        BusinessException e = assertThrows(BusinessException.class, () -> service.placeOrder("u1",
                List.of(new OrderService.Item(2, 1), new OrderService.Item(3, 5))));
        assertEquals(BusinessException.Kind.CONFLICT, e.kind());
        assertEquals(5, stock.findQuantity(2), "鼠标的库存应该被回滚");
    }
}
```

不启动 Spring、不发 HTTP，几毫秒跑完。Python 版是 `pytest -q`，3 个用例同样毫秒级完成。

### 第 7 步：让规则自动生效，不靠自觉

分层规则如果只写在文档里，半年后一定会被破坏：某个赶工的晚上，有人在 Controller 里直接注入了 Repository 查个数，「就这一次」。然后第二次、第三次……

解决办法是**把规则写成测试**，违反了规则，构建就失败，代码合不进主干。

**Java 用 ArchUnit**（[LayeredArchitectureTest.java](../../code/02-macro/layered/java/src/test/java/com/example/layered/LayeredArchitectureTest.java)）：

```java
@ArchTest
static final ArchRule layers = layeredArchitecture().consideringOnlyDependenciesInLayers()
        .layer("Controller").definedBy("..controller..")
        .layer("Service").definedBy("..service..")
        .layer("Repository").definedBy("..repository..")
        .layer("Domain").definedBy("..domain..")
        .whereLayer("Controller").mayNotBeAccessedByAnyLayer()
        .whereLayer("Service").mayOnlyBeAccessedByLayers("Controller")
        .whereLayer("Repository").mayOnlyBeAccessedByLayers("Service")
        .whereLayer("Domain").mayOnlyBeAccessedByLayers("Controller", "Service", "Repository");

/** 业务层不应该知道 HTTP 的存在 */
@ArchTest
static final ArchRule serviceKnowsNothingAboutWeb = noClasses().that().resideInAPackage("..service..")
        .should().dependOnClassesThat().resideInAnyPackage("org.springframework.web..", "org.springframework.http..");
```

**Python 用 import-linter**（[.importlinter](../../code/02-macro/layered/python/.importlinter)）：

```ini
[importlinter:contract:layers]
name = 分层：main → api → services → repositories → domain，下层不能依赖上层
type = layers
layers =
    app.main
    app.api
    app.services
    app.repositories
    app.domain

[importlinter:contract:api-no-repo]
name = 表现层（api）不能直接 import 数据访问层（repositories）
type = forbidden
source_modules = app.api
forbidden_modules = app.repositories
allow_indirect_imports = True
```

我们故意破坏一次：在 Controller 里直接注入 `StockRepository`。`mvn test` 立刻失败：

```
Architecture Violation [Priority: MEDIUM] - Rule 'Layered architecture ...
where layer 'Repository' may only be accessed by layers ['Service'] ...' was violated (2 times):
Field <...controller.OrderController.stockRepository> has type <...repository.StockRepository>
Method <...controller.OrderController.stock(long)> calls method <...repository.StockRepository.findQuantity(long)>
```

Python 这边 `lint-imports` 也一样拦住：

```
表现层（api）不能直接 import 数据访问层（repositories）
app.api is not allowed to import app.repositories:
-   app.api -> app.repositories (l.17)
```

把 `mvn test` 和 `lint-imports` 放进 CI（GitHub Actions、GitLab CI、Jenkins），规则就能长期守住。

---

## 2.2.5 每一层该放什么、不该放什么

这张表是这一节最实用的部分，写代码时拿不准就来查：

| 问题 | 表现层 | 业务层 | 数据访问层 |
| --- | --- | --- | --- |
| 解析 JSON、读 URL 参数、读请求头 | ✅ | ❌ | ❌ |
| 格式校验（字段必填、手机号格式） | ✅ 用 Bean Validation / Pydantic | 可以再兜底 | ❌ |
| 业务校验（库存够不够、能不能退款） | ❌ | ✅ | ❌ |
| 计算（满减、运费、积分） | ❌ | ✅ | ❌ |
| 开启和提交事务 | ❌ | ✅ `@Transactional` | ❌ |
| 写 SQL、调用 ORM | ❌ | ❌ | ✅ |
| HTTP 状态码、错误消息格式 | ✅ | ❌ 只抛业务异常 | ❌ |
| 调用外部服务（短信、支付） | ❌ | ✅ 通过一个封装类调用 | ❌ |
| 权限：「这个用户能不能看这个订单」 | 登录态在这里取 | 规则在这里判断 | ❌ |
| 缓存 | ❌ | ✅ 或在 Repository 外包一层 | 也可以 |

两个经验：

- **判断一段代码该放哪一层，问自己：「如果入口从 HTTP 换成定时任务，这段代码还需要吗？」** 需要，就不该放在表现层。
- **再问：「如果数据库从 MySQL 换成 MongoDB，这段代码要改吗？」** 要改，就该放在数据访问层，不要漏到业务层。

---

## 2.2.6 分层的好处和代价

| 好处 | 说明 |
| --- | --- |
| 职责清楚 | 每一层只干一类事，新人看目录就知道代码在哪 |
| 业务可复用 | 同一个 `placeOrder`，可以被 HTTP、定时任务、消息消费者、命令行调用 |
| 好测试 | 业务层可以脱离 Web 框架和数据库单独测试 |
| 好替换 | 换 ORM、换数据库，影响集中在数据访问层 |
| 好分工 | 有人专写接口，有人专写 SQL 优化，互不打扰 |
| 门槛低 | 几乎所有框架、教程、脚手架都是这个结构，人人都懂 |

| 代价 | 说明 |
| --- | --- |
| 代码变多 | 一个简单的查询要经过 Controller、Service、Repository 三个类，还有 DTO 转换 |
| 污水池 | 很多 Service 方法只是「原样转交」，没有任何逻辑（见下一节） |
| **按技术切，不按业务切** | 改一个功能（比如「下单」）要同时改三层；而「订单」和「库存」的代码在每一层里都混在一起 |
| 业务依赖数据库 | 业务层直接依赖 Repository 这个具体类，换存储、写测试时会被它绑住 |
| 不解决故障隔离 | 它仍然是单体：短信挂了照样拖垮下单，报表照样拖慢下单（2.1 的两个代价一个都没解决） |

最后一条要特别注意：**分层是代码组织的改善，不是运行时的改善**。2.1 里演示的「故障传染」「资源争抢」，分层之后一模一样。不要以为分了层系统就更稳了。

---

## 2.2.7 分层的三个常见坑

### 坑一：污水池（Sinkhole）

请求穿过某一层时，这一层什么也没做，只是原样转交给下一层。本节代码里的 `ProductService.findAll()` 就是：

```java
public List<Product> findAll() {
    return products.findAll();      // 什么也没做
}
```

**怎么看待它**：业界的经验法则是「**二八原则**」：如果 20% 左右的请求是污水池，正常，这是严格分层的合理代价；如果 80% 的请求都是污水池，说明这个系统大部分是简单的增删改查，分层可能过度了，可以考虑对纯查询放开为宽松分层，或者干脆用更轻的结构。

### 坑二：贫血模型 + 胖 Service

领域对象（`Order`、`Product`）只有字段，没有任何行为；所有规则都堆在 Service 里。一个 `OrderService` 写到三千行，里面全是 if-else。

这种对象叫**贫血模型**（Anemic Domain Model）。对于简单业务，它完全没问题，大多数项目都是这么写的；但当业务规则越来越多，就该考虑把规则搬回对象身上，比如 `order.applyDiscount()`、`stock.deduct(quantity)`。这是 2.4 节六边形架构和第 3 章 DDD 的主题。

### 坑三：按技术分层，业务边界消失

分层只切了「横向」的刀：表现层、业务层、数据层。可是在每一层内部，「订单」「库存」「商品」「用户」的代码全挤在一起。时间一长：

- `OrderService` 直接调用 `StockRepository` 改库存，
- `UserService` 直接调用 `OrderRepository` 查订单，
- 每个 Service 都依赖七八个 Repository……

这就是分层单体最常见的结局：**层次很清楚，业务边界一团乱**。想把「库存」拆出去变成独立服务时，你会发现它被几十个地方直接调用着。

解决办法，就是在横切的基础上**再纵切一刀**，按业务划分模块。这正是下一节 2.3 模块化单体的内容。

```
按技术分层（本节）                        按业务分模块 + 模块内分层（2.3）
┌───────────────────────────┐            ┌────────┬────────┬────────┐
│ controller：订单 库存 商品 │            │ 订单    │ 库存    │ 商品    │
├───────────────────────────┤            │ api    │ api    │ api    │
│ service：  订单 库存 商品  │     →      │ service│ service│ service│
├───────────────────────────┤            │ repo   │ repo   │ repo   │
│ repository：订单 库存 商品 │            └────────┴────────┴────────┘
└───────────────────────────┘             模块之间只能走公开接口
```

---

## 2.2.8 什么时候选分层，什么时候别只靠它

### 适合的信号

| 信号 | 说明 |
| --- | --- |
| 几乎所有 Web 后端项目 | 三层是默认结构，成本很低，收益明确 |
| 团队里新人多 | 结构人人都懂，上手快 |
| 有多种入口（HTTP、定时任务、消息） | 业务层可以被复用 |
| 想给业务规则写单元测试 | 业务层独立出来才好测 |
| 业务以增删改查为主，规则不算复杂 | 三层足够，不必上更重的架构 |

### 只靠分层不够的信号

| 信号 | 说明 | 往哪走 |
| --- | --- | --- |
| Service 之间互相调用成网，改一处坏三处 | 业务边界没划清 | 2.3 模块化单体 |
| 一个 Service 几千行，全是 if-else | 业务规则太复杂，贫血模型撑不住 | 2.4 六边形 + 第 3 章 DDD |
| 业务规则测试离不开数据库 | 业务层被具体的 Repository 绑死了 | 2.4 六边形（依赖倒置） |
| 一半以上的方法是污水池 | 结构太重了 | 放宽为宽松分层，或者用更轻的写法 |
| 多个团队在同一个代码库互相等发布 | 这是部署维度的问题，分层解决不了 | 2.6 微服务 / 2.10 演进 |

### 决策树

```mermaid
flowchart TD
    A[一个应用内部怎么组织代码?] --> B{是一次性脚本、原型<br/>或者只有几个接口?}
    B -- 是 --> X[随便写，单文件也行<br/>别过度设计]
    B -- 否 --> C{业务能清楚地分成<br/>几块（订单/库存/商品…）<br/>而且会继续长大?}
    C -- 否 --> L[经典三层<br/>Controller → Service → Repository<br/>本节]
    C -- 是 --> D{某些模块的业务规则<br/>特别复杂、经常变?}
    D -- 否 --> MM[模块化单体<br/>模块内部用三层<br/>2.3 节]
    D -- 是 --> H[模块化单体<br/>复杂模块内部用六边形 / DDD<br/>2.3 + 2.4 节]
```

---

## 2.2.9 和相邻架构怎么取舍

| 对比 | 分层（本节） | 模块化单体（2.3） | 六边形 / 整洁架构（2.4） |
| --- | --- | --- | --- |
| 切的方向 | 横切：按技术职责 | 纵切：按业务 | 由内而外：业务核心在中间 |
| 依赖方向 | 业务层 → 数据访问层 | 模块 → 其他模块的公开接口 | 数据库、框架 → 业务核心（**反过来**） |
| 业务核心能不能脱离数据库测试 | 一般不能（依赖具体 Repository） | 看模块内部怎么写 | 能，这是它的主要目的 |
| 代码量 | 少 | 中 | 多（接口、适配器） |
| 学习成本 | 低 | 中 | 中到高 |
| 能不能组合 | 是其他两个的基础 | 模块内部常用分层 | 常用在复杂模块的内部 |

一句话：**分层是起点，模块化管业务边界，六边形管业务核心的独立性。三者经常一起出现，而不是三选一。**

另外两个常被混淆的概念：

- **MVC 不等于分层架构**。MVC 是表现层内部的模式（Model、View、Controller），讲的是「页面怎么组织」；分层架构讲的是「整个应用怎么组织」。Spring MVC 的 `@Controller` 只是分层里表现层的一部分。
- **分层 ≠ 分服务**。有人把「表现层」「业务层」「数据层」拆成三个独立部署的服务，这叫**物理分层**（Tier），以前的三层 C/S、B/S 架构就是这样。现在的 Web 后端很少这么做，因为它把每次调用都变成了网络调用，却没换来业务上的独立。

---

## 2.2.10 相关的框架和工具

| 用途 | Java | Python |
| --- | --- | --- |
| 表现层 | Spring MVC（`@RestController`）、Spring WebFlux | FastAPI（`APIRouter`）、Django View、Flask Blueprint |
| 参数校验 | Bean Validation（`@Valid`、`@NotNull`） | Pydantic |
| 业务层 | Spring `@Service` + `@Transactional` | 普通类 + SQLAlchemy session / Django `transaction.atomic` |
| 数据访问层 | **Spring Data JPA**、**MyBatis** / MyBatis-Plus、jOOQ | **SQLAlchemy**、Django ORM、Tortoise ORM |
| DTO 转换 | **MapStruct**（编译期生成转换代码）、ModelMapper | Pydantic `model_validate` / `model_dump` |
| 依赖注入 | Spring 容器（构造器注入） | FastAPI `Depends`、手动组装、dependency-injector |
| **分层规则检查** | **ArchUnit**、jQAssistant | **import-linter**、pytestarch |
| 脚手架 | Spring Initializr、JHipster | cookiecutter、FastAPI 官方全栈模板 |

---

## 2.2.11 常见误区

**误区一：分了层，系统就更稳定、更快了。**
分层只改变代码组织，不改变运行方式。故障传染、资源争抢一点没变；多了几次方法调用和对象转换，性能甚至略降（通常可以忽略）。

**误区二：每一层都必须有接口 + 实现类。**
`OrderService` 接口 + `OrderServiceImpl` 实现，如果永远只有一个实现，接口只是噪音。Spring 早就不需要接口也能做事务和 AOP。需要多种实现、或者要隔离外部依赖时，再抽接口（2.4 节会讲什么时候抽接口是有意义的）。

**误区三：Controller 直接返回数据库实体，省得写 DTO。**
短期省事，长期麻烦：数据库加一个字段，接口就多返回一个字段（可能是敏感字段，比如用户密码的哈希）；前端要改字段名，就得改数据库。对外的接口，用 DTO。

**误区四：业务规则写在 SQL 或存储过程里。**
「满 300 减 30」写进一条 SQL，数据访问层就在做业务层的事了。这样的规则难测试、难看懂、换数据库要重写。

**误区五：分层就是全部。**
分层只回答了「横向怎么切」。业务大了之后，「纵向怎么切」（模块边界）往往更重要，见 2.3 节。

---

## 2.2.12 检查清单

- [ ] 目录或包结构里能一眼看出表现层、业务层、数据访问层吗？
- [ ] 表现层里**没有**业务判断（库存够不够、怎么算钱）吗？
- [ ] 业务层里**没有** `import` Web 框架（`fastapi`、`org.springframework.web`）吗？
- [ ] 业务层里**没有**直接写 SQL 吗？
- [ ] 事务边界定在业务层吗？
- [ ] 对外接口用的是 DTO，而不是直接返回数据库实体吗？
- [ ] 业务层可以不启动 Web 服务器就跑单元测试吗？
- [ ] 分层规则用 ArchUnit 或 import-linter 写成测试、放进 CI 了吗？
- [ ] 不同业务（订单、库存、商品）之间有没有边界？没有的话，读 2.3 节。

---

## 练习

1. **跑起来**：运行 `code/02-macro/layered`，执行 `scripts/demo.py`，对照服务端日志，画出一次下单经过各层的时序图。
2. **加一个入口**：给 Python 版加一个命令行入口 `python -m app.cli u1 1 2`（用户 u1 买 1 号商品 2 件），复用 `OrderService`。你需要改业务层吗？改了几行？
3. **破坏并修复**：在 Java 版的 `OrderService` 里 `import org.springframework.http.HttpStatus`，并抛出一个带状态码的异常。运行 `mvn test`，看哪条规则报错，然后改回正确的写法。
4. **放哪一层**：下面这些代码该放在哪一层？
   - (a) 检查手机号是不是 11 位数字
   - (b) 检查这个用户今天是不是已经领过优惠券
   - (c) `SELECT COUNT(*) FROM coupon_record WHERE user_id = ? AND date = ?`
   - (d) 把「已领取」错误翻译成 HTTP 409 和一段提示文案
   - (e) 领券成功后发一条站内信

<details>
<summary>练习 2 参考答案</summary>

新建 `app/cli.py`：

```python
import sys
from app.main import app          # 复用 main.py 里组装好的对象

def main() -> None:
    user_id, product_id, qty = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    from app.services import Item
    order = app.state.order_service.place_order(user_id, [Item(product_id, qty)])
    print(f"下单成功：订单 {order.id}，应付 {order.total} 元")

if __name__ == "__main__":
    main()
```

业务层**一行都不用改**。这就是「前台换成外卖接单员，后厨不用动」。

注意 `cli.py` 和 `main.py` 一样属于最上层的「入口 / 组装」，如果要让 import-linter 检查它，可以把它加到 `layers` 的最上面一行。

</details>

<details>
<summary>练习 3 参考答案</summary>

`serviceKnowsNothingAboutWeb` 这条规则会报错：业务层依赖了 `org.springframework.http`。

正确写法是业务层抛 `BusinessException`（只带错误类型 `CONFLICT` 等），由 `OrderController` 的 `@ExceptionHandler` 翻译成 HTTP 状态码。这样业务层被定时任务调用时，也不会出现一个莫名其妙的「HTTP 409」。

</details>

<details>
<summary>练习 4 参考答案</summary>

- (a) **表现层**：这是格式校验，用 Bean Validation（`@Pattern`）或 Pydantic 的字段校验。业务层可以再兜底一次，但首先在入口挡住。
- (b) **业务层**：「每人每天限领一次」是业务规则。
- (c) **数据访问层**：这是一条具体的 SQL，放在 `CouponRecordRepository.countByUserAndDate(...)` 里。
- (d) **表现层**：状态码和提示文案是 HTTP 接口的事。业务层只抛「已领取」这个业务异常。
- (e) **业务层**负责「决定要发」，具体怎么发（调用站内信系统的接口）封装在一个通知类里，业务层调用它。到了 2.3 节，更好的做法是发布一个「优惠券已领取」事件，由通知模块自己决定发什么。

</details>

---

**上一节**：[2.1 单体架构：小饭馆的厨房](./01-monolith.md)　｜　**下一节**：[2.3 模块化单体：一个厨房里分出独立的灶台](./03-modular-monolith.md)
