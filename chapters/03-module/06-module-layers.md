# 3.6 模块内部的分层：每一层放什么

> 📺 配套视频：[videos/ch03-06-module-layers.mp4](../../videos/ch03-06-module-layers.mp4) ｜ 💻 代码：[code/03-module/module-layers](../../code/03-module/module-layers/)

第 2 章的 [2.2 分层架构](../02-macro/02-layered.md) 从整个系统的角度讲过「表现层、业务层、数据层，依赖只能向下」。那一节回答的是**要不要分层**。

这一节钻进**一个模块的内部**，回答写代码时每天都会碰到的具体问题：

- 一个请求进来，校验写在 Controller 还是 Service？写在 DTO 注解上还是写在实体里？
- DTO、命令对象、领域对象、数据库实体，到底要几个类？是不是越多越好？
- `@Transactional` 加在哪一层？为什么有时候加了也不回滚？
- 业务规则放在 Service 里（贫血模型）和放在对象里（充血模型），差别到底有多大？什么时候贫血就够了？

为了让对比有说服力，示例代码用**同一个下单需求**写了两遍：一遍分层加充血模型，一遍贫血模型。测试对两个入口跑同一组场景，证明它们对外行为完全一样，差别只在代码组织。Java 用 Spring Boot，Python 用 FastAPI：

```bash
cd code/03-module/module-layers/java && mvn test            # 21 个测试
cd code/03-module/module-layers/python && pytest -q && python demo.py   # 18 passed
```

---

## 3.6.1 先用厨房理解：一张点菜单经过几双手

还是开餐厅。客人点了一份宫保鸡丁，这张单子要经过几个人：

1. **服务员**（web 层）：听客人说，写成标准格式的点菜单。客人说「来个那个辣的鸡」，服务员要翻译成「宫保鸡丁 × 1」。客人说「来负一份」，服务员当场就说「这不行」，**根本不会把单子送进厨房**。服务员不懂怎么炒菜，也不该懂。
2. **厨师长**（应用层）：拿到单子，安排今天这一单怎么做：先去冷库拿鸡肉，再交给炒锅师傅，最后装盘出菜。厨师长自己**不掌勺**，他的价值是「安排顺序」和「出了问题整单撤回」：如果炒到一半发现花生没了，前面切好的鸡肉要退回冷库，不能留一盘半成品。
3. **炒锅师傅**（领域层）：真正懂菜的人。「宫保鸡丁辣度不能超过三级」「一锅最多炒五份」，这些规矩在他脑子里，不管单子是服务员送来的还是外卖平台送来的，规矩都一样。
4. **冷库管理员**（基础设施层）：只管东西放在哪、怎么取。鸡肉放第几层、用什么温度，厨师长不关心。

两个关键点：

- **服务员的校验和厨师的规矩是两回事**。「负一份」是格式问题，服务员挡；「一锅最多五份」是业务规矩，厨师管。客人点两次「宫保鸡丁 × 3」，服务员看每一行都合法，合在一起是 6 份，超了一锅，这只有厨师知道。
- **整单撤回是厨师长的事**。不是冷库管理员每取一样东西就记一笔账，而是厨师长说「这一单作废」，所有动作一起撤销。这就是**事务边界**。

---

## 3.6.2 痛点：不分清楚会怎样

先看一段很多项目里都能找到的代码。功能完全正确，问题在于所有东西都搅在一个方法里：

```java
@PostMapping("/orders")
@Transactional
public Map<String, Object> place(@RequestBody Map<String, Object> body) {
    List<Map<String, Object>> items = (List<Map<String, Object>>) body.get("items");
    if (items == null || items.isEmpty()) throw new RuntimeException("至少一件");
    long total = 0;
    for (var item : items) {
        int qty = (Integer) item.get("quantity");
        if (qty <= 0 || qty > 99) throw new RuntimeException("数量不对");
        var row = jdbc.queryForMap("SELECT * FROM product WHERE sku=?", item.get("sku"));
        total += (Long) row.get("price_cents") * qty;
        jdbc.update("UPDATE product SET stock=stock-? WHERE sku=?", qty, item.get("sku"));
    }
    if (total > 5_000_000) throw new RuntimeException("超过 5 万");
    // ... 插入订单、调短信接口、返回 Map
}
```

这段代码一年后会出这些问题：

| 症状 | 根因 |
|---|---|
| 消息队列要复用下单逻辑，只能复制粘贴 | 业务规则写在 Controller 里，和 HTTP 绑死 |
| 前端说「数量不对」到底是哪一行哪个字段？ | 格式校验没有统一出口，错误信息靠手写 |
| 所有错误都是 500 | 没有区分「客户端传错了」和「业务不允许」 |
| 同款商品分两行下单，绕过了 99 的上限 | 规则只检查单行，没有一个地方守「合并后」的不变量 |
| 先扣库存后检查总额，超限时库存扣了又要回滚 | 规则检查和数据库写操作交错，顺序全靠细心 |
| 短信接口慢了 3 秒，数据库连接被占 3 秒 | 远程调用被包进了事务 |
| 测「5 万上限」要启动 Spring、建表、灌数据 | 规则和 SQL 搅在一起，没法单独测 |

分层要解决的就是这张表。下面一层一层看。

---

## 3.6.3 四层各管什么

示例的包结构就是分层本身：

```
com.example.layers
├── web              接 HTTP：DTO、格式校验、异常转状态码
├── application      编排一次用例：开事务、调仓储、调领域对象
├── domain           业务规则本身：Order 守住不变量；仓储接口
└── infrastructure   仓储的 JDBC 实现
```

Python 版一一对应：`schemas.py` 和 `web.py` 是 web 层，`application.py`、`domain.py`、`infrastructure.py` 各是一层。

每一层的职责，用一张表说清楚，**「不该放」那一列比「该放」更重要**：

| 层 | 该放 | 不该放 | 示例里的类 |
|---|---|---|---|
| web | 路由、请求 DTO、响应 DTO、格式校验、异常到状态码的映射、鉴权注解 | 业务 if、SQL、`@Transactional` | `OrderController`、`PlaceOrderRequest`、`GlobalExceptionHandler` |
| application | 一个 public 方法一个用例；开事务；查仓储；调领域对象；发事件；调外部服务 | 业务规则的判断（「超过 99 就报错」这种 if） | `OrderApplicationService` |
| domain | 实体、值对象、不变量、领域服务、仓储**接口**、领域异常 | 任何框架注解、HTTP 状态码、SQL | `Order`、`OrderLine`、`Product`、`DomainException` |
| infrastructure | 仓储实现、SQL、ORM 映射、第三方客户端 | 业务判断 | `JdbcOrderRepository`、`JdbcProductRepository` |

依赖方向是 web → application → domain ← infrastructure。注意 infrastructure 的箭头**指向** domain：仓储接口定义在 domain，实现在 infrastructure。这是 3.2 节讲过的依赖倒置，好处是 domain 不依赖任何技术细节，可以纯内存测试。

### 一个请求怎么穿过四层

```mermaid
sequenceDiagram
    participant C as 客户端
    participant W as web<br/>OrderController
    participant A as application<br/>OrderApplicationService
    participant D as domain<br/>Order
    participant I as infrastructure<br/>JdbcRepository
    C->>W: POST /api/orders (JSON)
    W->>W: @Valid 格式校验，不过就 400
    W->>A: placeOrder(PlaceOrderCommand)
    Note over A: @Transactional 开始
    A->>I: findBySku()
    A->>D: order.addLine(product, qty)
    D-->>A: 规则不过抛 DomainException
    A->>D: order.place()
    A->>I: deductStock() / save()
    Note over A: 提交，或任何异常回滚
    A-->>W: Order
    W-->>C: 201 OrderResponse，或 422
```

把应用服务的代码读一遍，你会发现它读起来就像一份清单，没有一个业务 if：

```java
@Transactional
public Order placeOrder(PlaceOrderCommand command) {
    Order order = Order.draft();
    for (PlaceOrderCommand.Item item : command.items()) {
        Product product = products.findBySku(item.sku())
                .orElseThrow(() -> new DomainException("PRODUCT_NOT_FOUND", "商品 " + item.sku() + " 不存在"));
        order.addLine(product, item.quantity());   // 规则在 Order 里
    }
    order.place();
    for (var line : order.lines()) {
        if (!products.deductStock(line.sku(), line.quantity())) {
            throw new DomainException("INSUFFICIENT_STOCK", line.name() + " 库存不足");
        }
    }
    orders.save(order);
    return order;
}
```

你可能会问：「`deductStock` 返回 false 就抛异常，这不也是业务 if 吗？」是的，这是个灰色地带。库存不足这件事，判断依据在数据库里（一条原子 UPDATE 的结果），领域对象没办法自己知道，所以由应用服务根据仓储的返回值来翻译成业务异常。经验法则是：**能在内存里、只看对象自己的数据就判断的规则，放领域对象；需要查库或调外部系统才能知道的，由应用服务编排**。

---

## 3.6.4 DTO：到底要几个类

新手最常见的两个极端：要么一个 `Order` 类从 Controller 一路传到数据库，要么每层都复制一个几乎一样的类，改一个字段要改五个地方。

先看示例里用了哪几个，以及**为什么不能省**：

| 类 | 所在层 | 它决定了什么 | 能不能省 |
|---|---|---|---|
| `PlaceOrderRequest` | web | 接口收什么 JSON，带格式校验注解 | 不能。接口契约要和内部模型解耦 |
| `PlaceOrderCommand` | application | 用例需要什么输入，和协议无关 | 简单项目可以省，直接用 Request |
| `Order` / `OrderLine` | domain | 业务规则和状态 | 不能，这是核心 |
| `OrderResponse` | web | 前端能看到什么字段、什么格式 | 不能。直接返回领域对象会泄露内部结构 |
| 数据库实体（PO） | infrastructure | 表结构映射 | 用 JdbcClient 时不需要；用 JPA 时看情况 |

为什么不直接把 `Order` 当响应返回？有三个现实原因：

1. **字段改名就是破坏性变更**。领域对象的字段是给业务用的，哪天你把 `lines` 改成 `items`，前端就挂了。
2. **会泄露不该给的东西**。领域对象上可能有成本价、内部状态、关联对象。JPA 实体还可能因为懒加载在序列化时触发一堆查询，甚至循环引用。
3. **格式需求不同**。前端想要 `"total": "120.00"` 这种展示字符串，领域对象里存的是分。这种展示逻辑放在 `OrderResponse.from()` 里刚刚好，不会污染领域。

`PlaceOrderCommand` 这一层是可选的。示例里加上它，是为了演示一个场景：**下单用例将来可能被消息队列、定时任务、命令行调用**，它们都没有 HTTP 请求体。应用层只认命令对象，谁都能构造它。贫血版的 `AnemicOrderService.placeOrder(PlaceOrderRequest)` 直接收 web DTO，批量导入的任务想复用，就得先伪造一个「请求」。

> 实用建议：Request 和 Response 一定要有；Command 在「同一个用例有两个以上入口」时再加；数据库实体只在用 ORM 且表结构和领域对象差别很大时才单独建。字段之间的转换，用一个静态 `from()` 方法或 MapStruct 这类工具生成，不要手写一堆 setter。

---

## 3.6.5 校验：两种校验，两个位置

这是这一节最想让你记住的一点：**校验分两种，放的位置不一样**。

| | 格式校验 | 业务校验 |
|---|---|---|
| 问的问题 | 「这个请求长得对不对？」 | 「这件事业务上允不允许？」 |
| 判断依据 | 只看单个字段本身 | 要看多个字段、对象状态、数据库 |
| 例子 | 非空、数量 1~99、最多 20 行、手机号格式 | 同款合并后超过 99、总额超 5 万、库存不足、订单已提交不能改 |
| 放在哪 | web 层 DTO（Bean Validation / pydantic） | 领域对象，或应用服务根据仓储结果判断 |
| 失败时 | **400** Bad Request | **422** Unprocessable Entity（或 409） |
| 谁该修 | 调用方的代码有 bug | 用户需要换个操作 |

### 格式校验：交给框架

Java 用 Bean Validation 注解，加在 DTO 上，Controller 方法参数上加 `@Valid` 触发：

```java
public record PlaceOrderRequest(
        @NotEmpty(message = "至少选一件商品")
        @Size(max = 20, message = "一次最多 20 行")
        List<@Valid Item> items) {

    public record Item(
            @NotBlank(message = "sku 不能为空") String sku,
            @Min(value = 1, message = "数量至少为 1")
            @Max(value = 99, message = "单行数量最多 99") int quantity) {
    }
}
```

Python 用 pydantic 的 `Field`，FastAPI 会自动校验：

```python
class ItemIn(BaseModel):
    sku: str = Field(min_length=1)
    quantity: int = Field(ge=1, le=99)

class PlaceOrderRequest(BaseModel):
    items: list[ItemIn] = Field(min_length=1, max_length=20)
```

注意一个细节：**FastAPI 默认对格式错误返回 422**，Spring 默认是 400。示例的 `web.py` 里把 FastAPI 的改成了 400，这样 422 就专门留给业务错误，前端看状态码就能分清是谁的问题。

### 业务校验：交给领域对象

「同款合并后不能超过 99」是格式校验做不到的。请求里两行 `PEN × 60`，每一行都合法，DTO 注解全部通过。只有把它们合并起来才知道是 120。这个规则写在 `Order.addLine()` 里：

```java
public void addLine(Product product, int quantity) {
    // ...
    // 先在副本上改，全部检查通过才替换：失败时订单保持原样，不会留下半个改动
    List<OrderLine> next = new ArrayList<>(lines);
    int index = indexOf(product.sku());
    if (index >= 0) {
        OrderLine old = next.get(index);
        int merged = old.quantity() + quantity;
        checkLineQuantity(product.sku(), merged);        // 合并后的数量
        next.set(index, new OrderLine(old.sku(), old.name(), old.unitPriceCents(), merged));
    } else {
        // ... 最多 20 行
    }
    long total = next.stream().mapToLong(OrderLine::subtotalCents).sum();
    if (total > MAX_TOTAL_CENTS) {
        throw new DomainException("TOTAL_LIMIT", "单笔订单不能超过 5 万元，请拆单");
    }
    lines.clear();
    lines.addAll(next);
}
```

测试用例 `mergedQuantityRule` 就是专门验证这件事的：请求通过了格式校验，被领域对象挡下，返回 422，笔的库存一件没动。

### 两处都检查，算不算重复？

`Order.addLine()` 里也检查了 `quantity <= 0`，DTO 上已经有 `@Min(1)`，看起来重复。这是**故意的**：

- DTO 的校验保护的是**这个接口**。
- 领域对象的校验保护的是**这个对象**。明天有人从定时任务、从后台管理、从单元测试里直接调 `addLine(-5)`，DTO 根本不在场。

领域对象不能假设调用方都守规矩。这点重复的代价很小，换来的是「不管从哪里进来，规则都守得住」。

### 异常怎么变成状态码

领域层只抛 `DomainException(code, message)`，完全不知道 400、422 这些数字。翻译集中在 web 层的一个地方：

```java
@RestControllerAdvice
public class GlobalExceptionHandler {
    @ExceptionHandler(MethodArgumentNotValidException.class)
    @ResponseStatus(HttpStatus.BAD_REQUEST)
    public ErrorResponse invalid(MethodArgumentNotValidException e) { ... }

    @ExceptionHandler(DomainException.class)
    @ResponseStatus(HttpStatus.UNPROCESSABLE_ENTITY)
    public ErrorResponse domain(DomainException e) {
        return new ErrorResponse(e.code(), e.getMessage(), List.of());
    }
}
```

FastAPI 里对应的是 `app.exception_handler(DomainError)`。统一出口带来一个很实在的好处：前端拿到的错误永远是 `{"code": "...", "message": "...", "fields": [...]}`，可以用 `code` 做多语言文案，用 `fields` 把红框标在具体输入框上。

---

## 3.6.6 事务边界：放在应用层，而且要真的生效

### 为什么是应用层

事务的含义是「这一组操作要么全成，要么全不成」。在下单这个例子里，「这一组」就是**一次用例**：查商品、加行、扣两件商品的库存、写订单、写订单行。它正好对应应用服务的一个 public 方法。

| 放在哪 | 结果 |
|---|---|
| Controller | 太宽。JSON 序列化、日志、甚至视图渲染都被包进事务，连接占用时间变长 |
| **应用服务** | **刚好。一个方法一个用例一个事务** |
| 仓储 | 太窄。每条 SQL 各自提交，第二件库存不足时第一件已经扣掉回不来 |
| 领域对象 | 不该有。领域对象不认识数据库 |

测试 `rollbackWhenSecondItemFails` 验证了这一点：请求是「笔 × 2，马克杯 × 5」，马克杯只有 1 件库存。笔先扣成功，马克杯失败抛异常，事务回滚，笔的库存回到 100，订单表里没有记录。

Python 版没有 `@Transactional`，用一个上下文管理器表达同样的意思：

```python
@contextmanager
def transaction(conn):
    conn.execute("BEGIN")
    try:
        yield
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    else:
        conn.execute("COMMIT")

# application.py
def place_order(self, items):
    with transaction(self.conn):    # 事务边界 = 用例边界
        ...
```

`connect()` 里用了 `isolation_level=None`，关掉 sqlite3 模块「自动帮你 BEGIN」的行为，事务何时开始、何时结束完全由这个 `with` 说了算，读代码一眼就看得出边界。

### 反例一：事务放在仓储层

`python/app/pitfall.py` 演示了「每个仓储方法自己开事务自己提交」的写法：

```python
class EagerCommitProductRepository:
    def deduct_stock(self, sku, quantity):
        with transaction(self.conn):      # 每次调用自己开、自己提交
            ...
```

单看每个方法都「有事务」，合起来却不是一个事务。测试 `test_pitfall_commit_per_repository_call` 跑出来，笔的库存停在 98：第一件已经提交了。

### 反例二：Spring 的自调用失效

Java 这边有个更隐蔽的坑。Spring 的 `@Transactional` 是靠**代理**实现的：别的 Bean 调用你的方法时，先经过代理开事务，再进入你的方法。但如果是同一个类里 `this.xxx()` 调用自己的另一个方法，走的是对象本身，**不经过代理**，注解就形同虚设：

```java
@Service
public class SelfInvocationOrderService {
    public void deductAll(Map<String, Integer> items) {
        this.doDeduct(items);            // 自调用：绕过了代理
    }

    @Transactional
    public void doDeduct(Map<String, Integer> items) { ... }
}
```

`SelfInvocationPitfallTest` 里有两个测试放在一起对比：通过 `deductAll` 调用，失败后笔的库存停在 98；直接从外部调 `doDeduct`，经过了代理，库存回到 100。

同样会让 `@Transactional` 静悄悄失效的情况还有：

- 注解加在 `private` 方法上（代理拦截不到）。
- 抛出的是**受检异常**。Spring 默认只对 `RuntimeException` 和 `Error` 回滚，抛 `IOException` 会提交。要么让业务异常继承 `RuntimeException`（示例的做法），要么写 `@Transactional(rollbackFor = Exception.class)`。
- 方法里自己 `try ... catch` 把异常吞了，代理根本不知道出过错。

### 远程调用不要放进事务

下单成功后要发短信、通知物流。如果把这些调用写在 `@Transactional` 方法里：

- 短信接口慢 3 秒，数据库连接和行锁就被占 3 秒，并发一高连接池就被耗光。
- 短信发出去了，后面写订单失败回滚了，用户收到一条「下单成功」的短信，订单却不存在。

正确的做法是**事务提交以后再发**。3.3 节和 3.5 节讲过两种方式：Spring 的 `@TransactionalEventListener(phase = AFTER_COMMIT)`，或者领域事件加事务外的发布。需要可靠投递时，用第 5 章会讲的本地消息表（Outbox）。

### 只读查询

`getOrder` 上标了 `@Transactional(readOnly = true)`。它不是必需的，但有两个好处：告诉读代码的人「这个方法不改数据」；部分数据库驱动和 ORM 会据此做优化，比如 Hibernate 会跳过脏检查。

---

## 3.6.7 贫血模型 vs 充血模型：同一个需求，两种写法

示例的 `anemic` 包里，用贫血模型把同一个需求又写了一遍。先看贫血的订单类：

```java
public class AnemicOrder {
    private Long id;
    private String status;
    private long totalCents;
    private List<AnemicOrderLine> lines = new ArrayList<>();
    // 只有 getter / setter
}
```

所有规则都在 `AnemicOrderService.placeOrder()` 一个方法里：查商品、合并同款、检查 99、检查 20 行、算总额、检查 5 万、扣库存、插订单、拼响应。代码约 70 行，逻辑全对，测试里两个入口跑出来的结果完全一样。

那差别在哪？把同一个场景放在一起看：

| 问题 | 充血模型（`Order`） | 贫血模型（`AnemicOrder` + Service） |
|---|---|---|
| 「99 的上限」写在哪 | `Order.checkLineQuantity`，只有一处 | Service 里；如果有第二个下单入口，很可能有第二处 |
| 有人 `setTotalCents(-1)` 会怎样 | 编译不过，没有这个方法 | 能改，规则被绕过 |
| 有人 `getLines().add(...)` 塞第 100 行 | `UnsupportedOperationException` | 能塞进去 |
| 测「合并后超 99」 | 纯单元测试，毫秒级，不要 Spring 不要库 | 要启动 Spring 和数据库 |
| 后台补单、批量导入复用下单逻辑 | 构造 `PlaceOrderCommand` 调应用服务；或直接用 `Order` | Service 收的是 web DTO，得先伪造一个请求 |
| 新加一条「VIP 上限 10 万」 | 改 `Order` 一个类 | 改 Service，再找找还有哪些地方算了总额 |
| 读懂这个用例 | 应用服务十几行一眼看完，规则去 `Order` 里看 | 一个 70 行的方法从头读到尾 |
| 代码量 | 类多几个 | 类少，一个文件搞定 |
| 上手难度 | 要理解聚合、不变量、仓储接口 | 谁都会写 |

用一句话说：**贫血模型的问题不是「规则写在 Service 里」，而是「规则没有一个固定的家」**。只有一个入口时，Service 就是那个家，问题不大；入口一多，规则就会被复制、被遗漏、被绕过。

### 什么时候贫血就够了

充血模型不是越多越好。下面这些情况，贫血模型加一个薄 Service 完全够用，硬上充血反而是过度设计：

- **纯 CRUD**：后台的「字典管理」「banner 配置」，增删改查，没有不变量要守。
- **规则极少而且只有一个入口**：一个内部工具，一个接口改一个状态。
- **数据只是搬运**：报表查询、数据导出、读多写少的查询接口。这类场景甚至不需要领域层，Controller 调一个查询服务直接返回 DTO 就行，这就是第 2 章讲的 CQRS 的思路。
- **团队对充血模型不熟，而且项目周期很短**：一个三个月就下线的活动系统，用大家都熟的写法更稳。

反过来，出现下面这些信号就该把规则收进对象：

- 同一条规则在两个以上的 Service 里出现过。
- 线上出过「某个入口忘了检查 xx」的 bug。
- 一个 Service 方法超过 100 行，里面一半是 if。
- 想测一条业务规则，却不得不启动整个应用。

### Spring Data JPA 用户特别注意

用 JPA 时很多人觉得「实体必须有无参构造和 setter，所以只能写贫血」。不是这样的：

- 无参构造可以是 `protected` 的，只给 JPA 用。
- 字段可以不写 setter，JPA 用字段访问（`@Access(AccessType.FIELD)`，默认就是字段访问，只要 `@Id` 写在字段上）。
- 集合字段对外返回 `Collections.unmodifiableList(...)`，增删通过聚合根的方法。

JPA 实体完全可以是充血的。真正要小心的是懒加载和级联保存，这在 3.5 节讲聚合边界时说过：聚合要小，跨聚合用 ID 引用。

---

## 3.6.8 优点和代价

| | 优点 | 代价 |
|---|---|---|
| web / application / domain / infrastructure 四层 | 每层可以单独读、单独测；换框架只动外层 | 类和包变多；简单需求也要穿过四层 |
| Request / Command / Response 分开 | 接口契约稳定；用例能被多个入口复用 | 要写转换代码；字段多时很烦 |
| 格式校验在 DTO，业务校验在领域 | 错误分类清楚（400 vs 422）；规则不会被绕过 | 少量重复检查；要教会团队区分两种校验 |
| 事务在应用层 | 一个用例一个事务，回滚范围正确 | 要警惕自调用、受检异常、远程调用这些坑 |
| 充血模型 | 规则有唯一的家；单元测试快；不变量守得住 | 学习成本；和 ORM 配合要多花心思 |
| 贫血模型 | 简单直接，人人会写 | 入口一多规则就散；只能靠集成测试 |

---

## 3.6.9 什么时候选：信号清单

**应该认真分四层、用充血模型的信号**：

- 业务规则多，而且规则之间有关联（合并后才能判断、要看总额）。
- 同一个用例有多个入口：HTTP、消息、定时任务、后台管理。
- 团队有三个人以上同时改这个模块。
- 这个模块会活很多年，会不断加规则。

**简化分层、用贫血就够的信号**：

- 主要是增删改查，没有需要守的不变量。
- 只有一个入口，规则写在一个 Service 方法里不超过二三十行。
- 读多写少，主要是查询和展示。
- 原型、活动页、很快就下线的系统。

**合并 Command 和 Request 的信号**：只有 HTTP 一个入口，而且短期内不会有第二个。

**必须单独建数据库实体（PO）的信号**：表结构是历史遗留的，和业务概念差别很大（比如一张宽表拆成好几个领域对象），或者一个领域对象要存到好几张表。

### 决策树

```mermaid
flowchart TD
    A[一个新模块要写] --> B{有需要守的业务不变量吗？<br/>合并、上限、状态流转}
    B -- 没有，基本是增删改查 --> C[Controller + 薄 Service + 贫血实体<br/>DTO 和格式校验照样要]
    B -- 有 --> D{同一个用例有两个以上入口吗？}
    D -- 只有 HTTP --> E[分层 + 充血模型<br/>Command 可以先省略]
    D -- 有消息、定时任务等 --> F[分层 + 充血模型 + Command 对象]
    C --> G{一条规则出现在两个以上 Service？<br/>或出过漏检查的 bug？}
    G -- 是 --> E
    G -- 否 --> C
    E --> H[事务放应用服务<br/>远程调用放事务提交后]
    F --> H
```

---

## 3.6.10 工具和现成的例子

| 关注点 | Spring 生态 | Python 生态 |
|---|---|---|
| 格式校验 | Bean Validation（Hibernate Validator）：`@NotBlank`、`@Size`、`@Valid`，分组校验 `@Validated(Group.class)` | pydantic：`Field(ge=1)`、`field_validator`、`model_validator` |
| 异常统一处理 | `@RestControllerAdvice` + `@ExceptionHandler`；Spring 6 的 `ProblemDetail`（RFC 9457 错误格式） | FastAPI `app.exception_handler(...)` |
| DTO 转换 | MapStruct（编译期生成，零反射）；简单场景用 record 的静态 `from()` | pydantic `model_validate(obj, from_attributes=True)` |
| 事务 | `@Transactional`、`TransactionTemplate`（编程式，适合要精确控制边界的地方）、`@TransactionalEventListener` | SQLAlchemy `Session.begin()`；sqlite3 用 `with conn:` 或自己写上下文管理器 |
| 分层规则检查 | ArchUnit：用单元测试断言「domain 不能依赖 web」（2.2 节有示例） | import-linter：在配置里声明层之间的依赖规则 |
| 仓储 | Spring Data JPA / JDBC、MyBatis、`JdbcClient` | SQLAlchemy、SQLModel、标准库 sqlite3 |

几个值得一提的细节：

- Spring 的 `TransactionTemplate` 是编程式事务。当你需要「这一段在事务里，后面那一段调外部接口不在事务里」时，它比注解更直观，也不受自调用问题影响。
- `ProblemDetail` 是 Spring 6 起内置的标准错误格式，字段是 `type`、`title`、`status`、`detail`。新项目可以直接用它代替自己定义的 `ErrorResponse`。
- FastAPI 的依赖注入 `Depends` 很适合做「一个请求一条连接」或「一个请求一个 Session」，示例的 `get_conn` 就是这么写的。

---

## 3.6.11 常见误区

1. **「分层就是建 controller、service、dao 三个包」**。包名只是形式。如果 service 里全是 SQL 拼接，controller 里全是业务 if，三个包也只是把一锅粥分到了三个碗里。判断标准是：**每一层「不该放」的东西，是不是真的没放**。

2. **「校验写一处就够了，两处是重复」**。格式校验和业务校验回答的是不同的问题。DTO 校验保护接口，领域校验保护对象，各有各的保护对象。

3. **「所有错误都返回 500 或者都返回 200 加错误码」**。前者让前端无法区分是谁的问题，监控里也全是噪音；后者让网关、监控、重试机制全部失灵。至少区分 400（格式）、404（不存在）、409 或 422（业务冲突）、500（我们的 bug）。

4. **「`@Transactional` 加上就一定生效」**。自调用、private 方法、受检异常、异常被 catch，这四种情况都会让它静悄悄失效。关键用例一定要写回滚测试，就像示例的 `rollbackWhenSecondItemFails`。

5. **「事务越大越安全」**。把远程调用、文件上传、发消息都包进事务，换来的是长事务、连接池耗尽、以及「外部动作已发生但数据回滚了」的不一致。

6. **「领域对象直接当响应返回，省事」**。省掉一个类，换来的是接口契约和内部模型绑死，以及 JPA 懒加载在序列化时炸掉。

7. **「充血模型就是把 Service 的代码全搬进实体」**。查库、调外部接口、发消息不该进实体。搬进去的只应该是「只看对象自己的数据就能判断的规则」。

8. **「贫血模型是反模式，一律不许用」**。增删改查模块用贫血模型是合理选择。反模式指的是「规则很多却没有固定的家」，不是贫血模型本身。

---

## 3.6.12 检查清单

写完一个模块，对照下面检查一遍：

- [ ] Controller 里没有业务 if，没有 SQL，没有 `@Transactional`。
- [ ] 每个接口有自己的 Request DTO 和 Response DTO，没有直接收发领域对象或数据库实体。
- [ ] 格式校验写在 DTO 上，失败返回 400，并且能告诉前端是哪个字段。
- [ ] 跨字段、跨对象、要查库的规则不在 DTO 上，而在领域对象或应用服务里，失败返回 422 或 409。
- [ ] 领域层不 import 任何 web、ORM、HTTP 相关的类。
- [ ] 仓储接口定义在领域层，实现在基础设施层。
- [ ] `@Transactional` 加在应用服务的 public 方法上，没有自调用，业务异常是运行时异常。
- [ ] 至少有一个测试验证「中途失败时前面的写操作被回滚」。
- [ ] 事务里没有远程调用、发短信、发消息。
- [ ] 业务规则可以不启动框架、不连数据库直接单元测试。
- [ ] 同一条业务规则在代码里只有一处实现。

---

## 3.6.13 练习题

**练习 1**：下面哪些校验应该写在 DTO 上，哪些应该写在领域对象里？

a) 收货人手机号必须是 11 位数字　b) 优惠券只能用于满 100 元的订单　c) 备注不超过 200 字　d) 已发货的订单不能修改地址　e) 同一个用户一天最多下 50 单

<details>
<summary>参考答案</summary>

- a)、c) 只看单个字段本身就能判断，是格式校验，写在 DTO 上，失败返回 400。
- b) 要看订单总额，是业务规则，写在 `Order`（比如 `applyCoupon` 方法）里。
- d) 要看订单当前状态，是业务规则，写在 `Order.changeAddress()` 里。
- e) 要查库统计今天的订单数，领域对象自己不知道，由应用服务查仓储后判断，或者交给一个领域服务。失败返回 422 或 429，看你们团队把它当业务限制还是频率限制。

</details>

**练习 2**：同事把 `@Transactional` 从 `OrderApplicationService.placeOrder` 挪到了 `OrderController.place` 上，说「反正都在一个调用链里」。测试全部通过了。这样改有什么问题？

<details>
<summary>参考答案</summary>

功能上确实能回滚，所以测试通过。问题有三个：

1. 事务范围变大，把 DTO 转换、响应序列化都包进去了，数据库连接占用时间变长。
2. 下单用例被消息消费者或定时任务调用时，它们直接调应用服务，**不经过 Controller，就没有事务了**。事务边界属于用例，不属于某个入口。
3. 违背了「Controller 不管事务」的分层约定，下一个人会以为 Controller 里写数据库操作也没关系。

</details>

**练习 3**：下面这段代码里，`updateStockAndLog` 抛出异常后，库存会回滚吗？为什么？怎么改？

```java
@Service
public class StockService {
    public void adjust(String sku, int qty) {
        updateStockAndLog(sku, qty);
    }

    @Transactional
    void updateStockAndLog(String sku, int qty) throws IOException {
        jdbc.update("UPDATE product SET stock = stock + ? WHERE sku = ?", qty, sku);
        writeAuditFile(sku, qty);   // 可能抛 IOException
    }
}
```

<details>
<summary>参考答案</summary>

不会回滚，有三个原因叠在一起：

1. `adjust` 调 `updateStockAndLog` 是自调用，不经过代理，注解不生效。
2. `updateStockAndLog` 不是 public 的（包级可见），代理拦截不到。
3. 即使事务生效，`IOException` 是受检异常，Spring 默认不回滚。

改法：把 `@Transactional(rollbackFor = Exception.class)` 加在外部调用的 public 方法 `adjust` 上，删掉内部方法上的注解。更进一步，写审计文件这种外部 IO 最好不放在事务里，改成事务提交后再写，或者把审计记录写进数据库同一个事务里。

</details>

**练习 4**：后台管理系统有一个「商品分类管理」模块：分类有名称、排序号、是否启用，支持增删改查，没有别的规则。你会用充血模型吗？分几层？

<details>
<summary>参考答案</summary>

不用充血模型。这是典型的纯 CRUD，没有需要守护的不变量。一个 Controller、一个薄 Service（或者直接用 Spring Data 的 Repository）、一个贫血实体就够了。

但 Request DTO、Response DTO 和格式校验仍然要有：名称非空、长度上限、排序号范围。这和用不用充血模型无关，是接口层的基本功。

如果后来加了「有商品的分类不能删除」「最多三级分类」这样的规则，再把它们收进 `Category` 对象里。

</details>

**练习 5**：动手题。在示例代码里加一个需求：「VIP 客户单笔上限是 10 万元，普通客户 5 万元」。请求体里加一个 `customerLevel` 字段。分别改充血版和贫血版，然后回答：

1. `customerLevel` 的取值校验（只能是 `NORMAL` 或 `VIP`）放在哪？
2. 「VIP 上限 10 万」这条规则放在哪？
3. 充血版和贫血版各改了几个文件？

<details>
<summary>参考答案</summary>

1. 取值校验是格式校验，放在 DTO 上。Java 可以把字段类型声明成枚举，Jackson 反序列化失败会被当作 400；Python 用 `Literal["NORMAL", "VIP"]` 或 `Enum`。
2. 上限规则是业务规则。充血版里，可以让 `Order.draft(CustomerLevel level)` 在创建时记住等级，`addLine` 里按等级取上限；也可以引入一个值对象 `OrderLimit`。应用服务只负责把等级传进去。
3. 充血版大约改 4 个文件：Request DTO、Command、应用服务（传参）、`Order`（规则），外加 `Order` 的单元测试。贫血版改 2 个文件：Request DTO 和 Service。贫血版改得更少，这正是它在规则少的时候的优势；但如果还有「后台补单」这个入口，贫血版要再改一个 Service，而充血版不用。

</details>

---

## 小结

- 模块内部分四层：web 管 HTTP，application 管编排和事务，domain 管规则，infrastructure 管存取。判断分得好不好，看每一层**不该放的东西**是不是真的没放。
- DTO 至少要有 Request 和 Response 两个，把接口契约和内部模型隔开；Command 在有多个入口时再加。
- 校验分两种：格式校验放 DTO，返回 400；业务校验放领域对象，返回 422。两处都检查不算重复。
- 事务边界等于用例边界，放在应用服务的 public 方法上。小心自调用、private、受检异常、吞异常四个坑，远程调用放到事务提交以后。
- 贫血模型的真正问题是「规则没有固定的家」。纯增删改查用贫血完全没问题；规则多、入口多时，把规则收进对象。

到这里，一个模块内部的结构就讲完了。下一节把这一章的内容收拢成一棵决策树：拿到一个模块级的设计问题，先问什么、再问什么，最后选哪种做法。

---

**上一节**：[3.5 DDD 战术设计：用一个订单聚合讲透](./05-ddd-tactical.md) ｜ **下一节**：[3.7 模块级决策树](./07-decision-tree.md)
