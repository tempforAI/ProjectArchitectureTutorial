# 3.5 DDD 战术设计：用一个订单聚合讲透

> 📺 配套视频：[videos/ch03-05-ddd-tactical.mp4](../../videos/ch03-05-ddd-tactical.mp4) ｜ 💻 代码：[code/03-module/ddd-tactical](../../code/03-module/ddd-tactical/)

前面几节讲的都是「一个类怎么写」「几个类怎么配合」。这一节往上走一步：**一组业务对象怎么组织，才能让业务规则不散落、不被绕过**。这正是 DDD（Domain-Driven Design，领域驱动设计）战术设计要解决的问题。

DDD 分两部分：

- **战略设计**：怎么把一个大业务切成几块，每一块有清晰的边界和自己的语言。第 2 章讲微服务拆分时提到的**限界上下文**（Bounded Context）就属于这部分。
- **战术设计**：在一块业务的内部，代码怎么组织。用到的「积木」有：值对象、实体、聚合、领域事件、领域服务、仓储、应用服务。

这一节只讲战术设计，而且只用**一个订单聚合**把这些积木全部串起来。代码不依赖任何框架：

```bash
cd code/03-module/ddd-tactical/java && mvn -q test && mvn -q compile exec:java
cd code/03-module/ddd-tactical/python && python demo.py && python -m pytest -q
```

---

## 3.5.1 先用厨房理解这几块积木

还是开餐厅。想想**一桌客人的点菜单**是怎么管的：

- **钞票**（值对象）：两张 100 元的钞票没有区别，你不会问「这是哪一张 100 元」，只关心面值。钞票也不会被「修改」，找零是换一张新的。
- **点菜单上的每一行**（实体）：「宫保鸡丁 × 2」这一行，可以改成 × 3，它还是「这桌的宫保鸡丁那一行」。它有身份，状态能变。
- **整张点菜单**（聚合，单子本身是聚合根）：加菜、退菜都要通过这张单子，单子负责保证规则：「一张单子最多 20 道菜」「已经结账的单子不能再加菜」「打折不能打成负数」。服务员不能绕过单子，直接跑到后厨改某道菜的分量。
- **「三号桌结账了」这句喊话**（领域事件）：结账这件事发生了，收银、保洁、后厨各自做自己的事。
- **会员折扣的计算**（领域服务）：要同时看会员卡等级和单子金额，这件事既不属于会员卡，也不属于单子，由收银台专门算。
- **单据柜**（仓储）：单子整张放进去、整张取出来，不会只取「宫保鸡丁那一行」。
- **前台的标准流程**（应用服务）：「取出单子，按客人要求加菜，算折扣，提交，存档，喊一声」。前台只管流程顺序，规则都在单子自己身上。

带着这个画面，我们来看代码。

## 3.5.2 痛点：没有聚合的订单是什么样

先看大多数项目一开始的写法，这种写法在第 2 章叫**贫血模型**：订单只是一个装数据的袋子，全是 getter 和 setter，规则都写在各种 Service 里。

```java
// 订单：只有数据
public class Order {
    private String status;
    private List<OrderLine> lines;
    private long discountCents;
    // getter / setter ...
}

// 规则散落在各个 Service 里
class CartService {
    void addItem(Order o, OrderLine line) {
        o.getLines().add(line);                    // 忘了检查订单状态
    }
}
class PromotionService {
    void applyCoupon(Order o, long cents) {
        o.setDiscountCents(cents);                 // 忘了检查优惠是否超过总额
    }
}
class AdminService {
    void fix(Order o) {
        o.setStatus("PAID");                       // 后台直接改状态，跳过了支付校验
    }
}
```

这种写法在业务简单时完全没问题。但随着规则变多，会出现几个典型的事故：

- **规则被绕过**。「已支付的订单不能加商品」写在 `CartService` 里，可后来有人在 `GiftService` 里也加商品，没写这个检查，结果已支付的订单被加了一个赠品，账对不上了。
- **规则重复且不一致**。「优惠不能超过总额」在 `PromotionService` 里检查了，在 `CouponService` 里检查了，在 `PointsService` 里忘了。三处写法还不一样。
- **不知道规则在哪**。新人问「订单有哪些业务规则」，没有人能回答，因为它们散落在十几个 Service 里。

**根本原因**：订单的数据可以被任何人、从任何地方随意修改。DDD 战术设计的核心思路就是反过来：**让对象自己守住自己的规则，外面只能通过有业务含义的方法来改它。**

---

## 3.5.3 值对象：金额不只是一个 long

最小的积木先讲。电商代码里，金额到处都是。最常见的写法是用 `long`（分）或者 `BigDecimal` 直接表示：

```java
long totalCents = ...;
long discountCents = ...;
long payable = totalCents - discountCents;       // 如果 discount 比 total 大呢？
long usd = ...; long cny = ...;
long sum = usd + cny;                            // 美元加人民币，编译器不拦你
```

**值对象**就是把这种「有业务含义的一组值」包成一个小类，让它自己保证合法：

```java
public record Money(long cents, String currency) {

    public Money {
        Objects.requireNonNull(currency, "币种不能为空");
        if (cents < 0) {
            throw new DomainException("金额不能为负数：" + cents);
        }
    }

    public Money plus(Money other) {
        sameCurrency(other);
        return new Money(cents + other.cents, currency);
    }

    public Money minus(Money other) {
        sameCurrency(other);
        return new Money(cents - other.cents, currency);   // 结果为负会在构造时被拒绝
    }

    public Money percent(int percent) {                     // 打折，四舍五入到分
        return new Money(Math.round(cents * percent / 100.0), currency);
    }
}
```

值对象有三个特征：

1. **没有身份，按值比较**。`Money.cny(100).equals(Money.cny(100))` 是 `true`。Java 的 `record` 和 Python 的 `@dataclass(frozen=True)` 都自动帮你实现了按值比较。
2. **不可变**。`a.plus(b)` 返回一个新对象，`a` 本身不变。这样它可以被放心地到处传递、共享，不用担心被谁偷偷改了。
3. **自己保证合法**。负数、币种不一致在构造或运算时就被拒绝。用到 `Money` 的地方，再也不用写 `if (amount < 0)` 了。

ID 也适合做成值对象：

```java
public record CustomerId(String value) {}
public record ProductId(String value) {}
```

看起来只是包了一层 String，有什么用？看这个方法签名：`addItem(String customerId, String productId)`，调用时把两个参数传反了，编译器发现不了，测试也可能发现不了（因为都是字符串）。换成 `addItem(CustomerId c, ProductId p)`，传反了直接编译失败。

**不用会怎样**：金额校验、币种检查、四舍五入规则散落在各处；同一个「金额」概念在不同地方有不同的处理方式；`long` 和 `String` 满天飞，参数容易传错。

**用过头会怎样**：把每个字段都包成值对象，`OrderRemark`、`ProductName`、`Quantity`……类的数量翻几倍，但很多包装里面什么规则都没有。判断标准：**这个值有没有自己的规则（取值范围、格式、运算）？是不是容易和别的同类型值混淆？** 两条都不沾，用普通类型就好。

## 3.5.4 实体：有身份、会变化

**实体**和值对象相反：它有身份，状态会变，但身份不变。订单里的「挂耳咖啡那一行」就是实体：数量可以从 2 变成 3，但它还是「这个订单里挂耳咖啡那一行」。

```java
public final class OrderLine {
    private final ProductId productId;     // 身份：在一个订单里，用商品区分不同的行
    private final String productName;
    private final Money unitPrice;         // 下单时的价格快照：商品以后调价，不影响已下的订单
    private int quantity;                  // 可变

    OrderLine(...) { ... }                 // 注意：包级可见，只有同一个包里的 Order 能创建

    void changeQuantity(int quantity) {    // 包级可见，外面改不了
        if (quantity < 1 || quantity > MAX_QUANTITY) {
            throw new DomainException("单个商品数量必须在 1 到 " + MAX_QUANTITY + " 之间：" + quantity);
        }
        this.quantity = quantity;
    }
}
```

注意两个细节：

- `unitPrice` 是**下单时的价格快照**。商品明天调价，已经下的订单不能跟着变。这是订单行和「商品」这个实体最大的区别。
- 构造方法和 `changeQuantity` 都是**包级可见**（没写 `public`）。外面的代码拿到一个 `OrderLine`，只能看，不能改。想改数量，必须通过 `Order`。原因下一小节讲。

| | 值对象 | 实体 |
| --- | --- | --- |
| 怎么判断相等 | 所有属性都相等 | 身份（ID）相等 |
| 能不能改 | 不能，改就是换一个新的 | 能，身份不变 |
| 例子 | 金额、地址、日期区间、各种 ID | 订单、订单行、顾客、商品 |
| 生活比喻 | 钞票 | 你的银行卡（余额变了，还是这张卡） |

## 3.5.5 聚合与聚合根：一组必须一起正确的对象

**聚合**是一组必须**一起保持正确**的对象，**聚合根**是这组对象唯一的入口。在本例里，`Order` 和它的所有 `OrderLine` 是一个聚合，`Order` 是聚合根。

为什么 `OrderLine` 不能被外面直接修改？看这条规则：「一个订单最多 20 种商品，同一种商品只占一行」。如果外面能直接拿到订单行列表往里加，这条规则谁来保证？只有让**所有修改都经过 `Order`**，`Order` 才有机会在每次修改前检查规则。

这些「任何时候都必须成立的规则」，在 DDD 里叫**不变量**（Invariant）。本例的订单聚合守住了 6 条：

1. 一个订单最多 20 种商品；同一种商品只占一行（重复加入就合并数量）；
2. 每行数量 1 到 99；
3. 下单时至少要有一行，应付金额不超过 5 万元；
4. 优惠不能超过商品总额（数量减少后，优惠自动收缩到新的总额）；
5. 只有草稿能改商品；只有已下单能支付，且支付金额必须等于应付金额；
6. 已支付的订单取消时要退款；已取消的订单不能再取消。

看看 `Order` 是怎么守住它们的（节选）：

```java
public class Order {
    private final OrderId id;
    private final CustomerId customerId;                         // 只存顾客的 ID，不持有 Customer 对象
    private final Map<ProductId, OrderLine> lines = new LinkedHashMap<>();
    private Money discount = Money.zero();
    private OrderStatus status = OrderStatus.DRAFT;
    private final List<DomainEvent> events = new ArrayList<>();

    public void addItem(ProductId productId, String name, Money unitPrice, int quantity) {
        mustBe(OrderStatus.DRAFT, "只有草稿订单能修改商品");
        OrderLine existing = lines.get(productId);
        if (existing != null) {
            existing.changeQuantity(existing.quantity() + quantity);   // 同一商品合并成一行
            return;
        }
        if (lines.size() >= MAX_LINES) {
            throw new DomainException("一个订单最多 " + MAX_LINES + " 种商品");
        }
        lines.put(productId, new OrderLine(productId, name, unitPrice, quantity));
    }

    public void place() {
        mustBe(OrderStatus.DRAFT, "订单已经提交过了");
        if (lines.isEmpty()) {
            throw new DomainException("订单里至少要有一件商品");
        }
        if (payable().greaterThan(MAX_PAYABLE)) {
            throw new DomainException("单笔订单不能超过 " + MAX_PAYABLE + "，请拆单");
        }
        status = OrderStatus.PLACED;
        events.add(new OrderPlaced(id, customerId, payable(), itemCount()));
    }

    public void pay(Money amount) {
        mustBe(OrderStatus.PLACED, "订单当前状态是「" + status.label + "」，不能支付");
        if (!amount.equals(payable())) {
            throw new DomainException("支付金额 " + amount + " 与应付金额 " + payable() + " 不一致");
        }
        status = OrderStatus.PAID;
        events.add(new OrderPaid(id, amount));
    }

    /** 只读视图：外面能看到订单行，但改不了 */
    public List<OrderLine> lines() {
        return List.copyOf(lines.values());
    }
}
```

几个要点：

- **没有一个 public setter**。没有 `setStatus`、没有 `setDiscount`。想改状态，只能调用 `place()`、`pay()`、`cancel()`，每个方法都先检查规则再修改。
- **方法名是业务语言**。`place()`、`pay()`、`cancel()`，产品经理也看得懂。对比贫血模型的 `setStatus("PAID")`，前者说的是「发生了什么」，后者只是「改了一个字段」。
- **`lines()` 返回只读副本**。外面拿到列表，调用 `.clear()` 或 `.add()` 会直接抛 `UnsupportedOperationException`。
- **先检查，再修改**。看 `addItem` 的合并逻辑：如果合并后超过 99 件，`changeQuantity` 会抛异常，原来的数量保持不变。不会出现「改了一半」的状态。测试里专门有一条 `合并后超过九十九件也不行` 验证这一点。

最妙的是测试变得非常简单。**不需要数据库、不需要 Spring**，new 一个订单，调方法，看结果：

```java
@Test
void 支付金额必须等于应付且下单后才能付() {
    Order o = draftWithCoffee(1);
    assertThrows(DomainException.class, () -> o.pay(Money.cny(5900)));   // 还没下单
    o.place();
    assertThrows(DomainException.class, () -> o.pay(Money.cny(5899)));  // 少付 1 分
    o.pay(Money.cny(5900));
    assertEquals(OrderStatus.PAID, o.status());
}
```

### 聚合边界怎么划：四条经验

聚合划得好不好，直接决定系统好不好写。这几条经验来自 DDD 社区多年的实践：

**1. 聚合要小**。只把「必须在同一时刻一起正确」的东西放进一个聚合。判断方法：问自己「如果 A 改了，B 必须**同时**改，否则数据就错了吗？」是，放一起；可以稍后再改（最终一致），分开。

举个例子：**库存要不要放进订单聚合？** 下单要扣库存，看起来关系很紧。但如果放进去，一个商品的库存会被成千上万个订单同时引用，每次下单都要锁住这个商品的库存，并发性能会非常差。而且「订单」和「库存」的生命周期完全不同。所以库存是另一个聚合，下单时通过领域事件或者应用服务分别处理。

**2. 聚合之间用 ID 引用**。`Order` 里存的是 `CustomerId`，不是 `Customer` 对象。这样加载一个订单时不会顺带把顾客、顾客的地址、顾客的历史订单全部加载出来；每个聚合也可以单独保存。

**3. 一个事务只修改一个聚合**。下单这个用例改了订单聚合；扣库存改的是库存聚合，放在另一个事务里，通过事件衔接。这条规则不是绝对的（单体应用里在一个本地事务里改两个聚合，有时也可以接受），但它能逼着你把聚合边界想清楚，将来拆服务时也会轻松很多。

**4. 聚合之间靠领域事件达成最终一致**。订单支付后，积分要增加、库存要从「锁定」变成「已扣」。这些都是别的聚合的事，通过 `OrderPaid` 事件通知它们。

**用过头会怎样**：最常见的错误是**聚合太大**。比如把「顾客」做成一个大聚合，里面包含顾客的所有订单、所有地址、所有优惠券。结果加载一个顾客要查十几张表；两个请求同时修改同一个顾客的不同订单，也会互相冲突（乐观锁版本号对不上）。

---

## 3.5.6 领域事件：聚合记下「发生了什么」

上一节讲的观察者模式，在 DDD 里有一个专门的形式：**领域事件**。它是聚合里发生的、业务关心的事，用过去时命名：`OrderPlaced`（已下单）、`OrderPaid`（已支付）、`OrderCancelled`（已取消）。

```java
public sealed interface DomainEvent {
    record OrderPlaced(OrderId orderId, CustomerId customerId, Money payable, int itemCount) implements DomainEvent {}
    record OrderPaid(OrderId orderId, Money amount) implements DomainEvent {}
    record OrderCancelled(OrderId orderId, String reason, boolean refundNeeded) implements DomainEvent {}
}
```

关键在于**谁来发布、什么时候发布**。本例的做法是：

1. 聚合在状态变化时，只是把事件**记**到自己的一个列表里（`events.add(...)`）；
2. 应用服务在**保存成功之后**，调用 `order.pullEvents()` 取出事件，再交给发布者发出去。

```java
order.place();                                 // 聚合记下 OrderPlaced
orders.save(order);                            // 保存
publisher.publish(order.pullEvents());         // 保存成功后才发布
```

为什么不在 `place()` 里直接发布？因为 `place()` 执行时还没保存。如果先发了「已下单」的短信，接着保存失败、事务回滚，用户就收到了一条假短信。

注意 `OrderCancelled` 里的 `refundNeeded` 字段：聚合知道「已支付的订单被取消了，需要退款」，但它**不负责退款**。退款是支付系统的事，它订阅这个事件自己去处理。订单聚合只需要准确地描述发生了什么。

**现成的例子**：

- Spring Data 提供了 `AbstractAggregateRoot` 基类：在聚合里调用 `registerEvent(...)` 记下事件，调用仓储的 `save()` 时 Spring 会自动发布。配合 `@TransactionalEventListener` 可以在事务提交后再处理。原理和本例的 `pullEvents()` 完全一样。
- 事件要跨服务、要保证不丢，需要配合第 2 章讲的消息队列和**本地消息表（Outbox）**：在同一个事务里把事件写进一张表，再由后台任务投递到消息队列。

## 3.5.7 领域服务：放不进任何一个聚合的业务规则

会员优惠规则：「金牌会员满 199 元打 95 折，银牌 98 折」。这条规则放在哪？

- 放进 `Order`？订单就得认识顾客等级，还得知道各个等级的折扣。订单的职责就变杂了。
- 放进 `Customer`？顾客就得知道订单的总额怎么算。也不对。

这种**需要多个聚合的信息、但仍然是纯业务规则**的逻辑，就放进**领域服务**：

```java
public class PricingService {
    static final Money MEMBER_THRESHOLD = Money.cny(19900);

    public Money memberDiscount(Order order, Customer customer) {
        Money total = order.total();
        if (customer.level() == Customer.Level.NORMAL || MEMBER_THRESHOLD.greaterThan(total)) {
            return Money.zero();
        }
        return total.minus(total.percent(customer.level().pricePercent));
    }
}
```

注意分工：领域服务**算出**优惠是多少，然后交给订单 `order.applyDiscount(discount)`；**优惠能不能用**（不能超过总额、只有草稿能用），仍然由订单自己检查。

领域服务的特征：**无状态**；**不碰数据库、不发消息**，只做业务计算；名字是业务名（`PricingService`），不是技术名。

**用过头会怎样**：这是 DDD 项目里最常见的退化方式。一开始只有一两个领域服务，后来大家觉得「写在领域服务里最省事」，规则一条条搬过去，聚合又变回了只有 getter/setter 的数据袋子，等于绕了一圈回到贫血模型。判断方法：**先试着把规则放进聚合，实在放不进去，再放进领域服务。**

## 3.5.8 仓储：一次存取一整个聚合

**仓储**（Repository）负责聚合的存取。它有两个关键点：

**1. 粒度是聚合，不是表。** 有 `OrderRepository`，但**没有** `OrderLineRepository`。订单行永远跟着订单一起加载、一起保存。如果允许单独保存订单行，聚合根守住的规则就又被绕过了。

**2. 接口在领域层，实现在基础设施层。**

```java
// 领域层：用业务语言描述「存」和「取」
public interface OrderRepository {
    void save(Order order);
    Optional<Order> findById(OrderId id);
}

// 基础设施层：具体怎么存。这里是内存版，换成 MySQL 时领域层一行不改
public class InMemoryOrderRepository implements OrderRepository { ... }
```

这正是 3.2 节讲的**依赖倒置**：领域层定义需要什么，基础设施层来实现。

**现成的例子**：Spring Data 的 `CrudRepository<Order, OrderId>` 就是仓储。用 JPA 时，订单和订单行之间配 `@OneToMany(cascade = ALL, orphanRemoval = true)`，保存订单时会连带保存订单行，正好符合「一次存取一整个聚合」。

**一个实用的折中**：仓储只负责「为了修改而加载聚合」。后台的订单列表、报表这类**只读查询**，不必通过仓储加载一个个完整的聚合，可以直接写 SQL 查出需要的字段。这就是轻量级的「读写分离」（CQRS 的思想），能避免为了显示一个列表而加载几千个完整的聚合。

## 3.5.9 应用服务：只编排，不写规则

最后一块积木把前面的全部串起来。**应用服务**一个用例一个方法，永远是这几步：

```java
public OrderId placeOrder(String customerId, List<Item> items) {
    Customer customer = customers.findById(new CustomerId(customerId))           // 1. 取出聚合
            .orElseThrow(() -> new DomainException("顾客不存在：" + customerId));
    Order order = Order.draft(customer.id());
    for (Item i : items) {
        order.addItem(new ProductId(i.productId()), i.name(), Money.cny(i.unitPriceCents()), i.quantity());
    }
    order.applyDiscount(pricing.memberDiscount(order, customer));               // 2. 调领域服务和聚合
    order.place();
    orders.save(order);                                                          // 3. 保存
    publisher.publish(order.pullEvents());                                       // 4. 发布事件
    return order.id();
}
```

你会发现这个方法里**一个 if 都没有**。所有业务判断都在 `Order` 和 `PricingService` 里。应用服务只是一个「流程编排者」，像前台按标准流程办事。

**事务边界**放在这一层：在 Spring 项目里，应用服务的每个 public 方法加 `@Transactional`。一个用例一个事务，一个事务只改一个聚合。下一节 3.6 会专门讲 Controller、应用服务、领域、仓储各自放什么。

## 3.5.10 把积木拼起来：依赖方向

```mermaid
flowchart TB
    subgraph app[应用层]
        AS[OrderApplicationService<br/>编排用例 · 事务边界]
    end
    subgraph domain[领域层：不依赖任何框架]
        O[Order 聚合根]
        OL[OrderLine 实体]
        M[Money 等值对象]
        PS[PricingService 领域服务]
        E[领域事件]
        R[OrderRepository 接口]
    end
    subgraph infra[基础设施层]
        IR[InMemory / Jdbc OrderRepository]
        EP[事件发布实现]
    end
    AS --> O
    AS --> PS
    AS --> R
    O --> OL
    O --> M
    O --> E
    IR -.实现.-> R
    EP -.实现.-> AS
```

依赖只往一个方向走：应用层依赖领域层；基础设施层实现领域层和应用层定义的接口；**领域层谁都不依赖**。这意味着你可以在没有数据库、没有 Spring、没有网络的情况下，测试全部业务规则。本例 Java 版的 17 个测试、Python 版的 14 个测试，全部在一秒内跑完。

在 Java 里，可以用 **ArchUnit** 写一条测试，自动检查「`domain` 包不能依赖 `infrastructure` 包和 Spring」，防止有人不小心破坏这个方向。

---

## 3.5.11 优点和代价

| | 贫血模型 + Service | DDD 战术设计 |
| --- | --- | --- |
| 业务规则在哪 | 散落在各个 Service | 集中在聚合和值对象里 |
| 规则会不会被绕过 | 容易，任何地方都能 set | 很难，只有聚合根能改 |
| 读懂规则 | 要翻十几个 Service | 读一个聚合类 |
| 单元测试 | 往往要 mock 一堆依赖 | new 出来就能测 |
| 学习成本 | 低，人人都会 | 高，要理解聚合、不变量、事件 |
| 和 ORM 配合 | 天然契合 | 要处理私有字段映射、集合级联、懒加载 |
| 简单增删改查 | 写得很快 | 显得啰嗦 |
| 适合 | 规则少、以数据录入和查询为主 | 规则多、状态变化复杂、长期演进 |

## 3.5.12 什么时候用：信号清单

**适合用 DDD 战术设计的信号**：

- 业务规则多，而且规则之间有关联（比如订单、支付、售后、优惠的各种组合）；
- 有复杂的状态变化，并且出过「状态被改错」的事故；
- 同一条规则在好几个 Service 里重复，而且已经不一致了；
- 这块业务是公司的核心，会存在很多年、有很多人维护；
- 产品和开发经常因为「这个词到底是什么意思」吵架（这时候先统一语言，再落到代码）。

**不必用的信号**：

- 后台管理、配置维护这类以**增删改查**为主、几乎没有业务规则的模块；
- 报表、数据导出这类**只读**的功能；
- 原型、一次性项目、生命周期很短的活动页；
- 团队里没有人熟悉 DDD，又没有时间学（半懂不懂的 DDD 往往比贫血模型更乱）。

一个项目里**可以混用**：订单、支付这类核心模块用 DDD，后台配置模块用简单的增删改查。不必全公司统一。

### 决策树

```mermaid
flowchart TD
    A[一个业务模块] --> B{业务规则多吗?<br/>状态变化复杂吗?}
    B -->|几乎只有增删改查| C[贫血模型 + Service<br/>简单直接]
    B -->|规则多| D{规则在多处重复<br/>或者被绕过过?}
    D -->|还没有| E[先把规则方法<br/>搬到实体上<br/>充血一点点]
    D -->|有| F[识别聚合:<br/>哪些东西必须同时正确?]
    F --> G{聚合会不会太大?<br/>被高并发同时修改?}
    G -->|会| H[拆小聚合<br/>用 ID 引用<br/>用事件做最终一致]
    G -->|不会| I[聚合根守住不变量<br/>值对象封装概念]
    H --> I
    I --> J{规则需要多个聚合的信息?}
    J -->|是| K[领域服务]
    J -->|否| L[放进聚合]
```

## 3.5.13 工具和现成的例子

- **Spring Data**：`CrudRepository` 就是仓储；`AbstractAggregateRoot` 和 `@DomainEvents` 帮聚合记录并自动发布领域事件。
- **jMolecules**：提供 `@AggregateRoot`、`@ValueObject`、`@Entity` 等注解，让代码直接标明自己是什么积木，还能配合 ArchUnit 自动检查规则。
- **ArchUnit**：用单元测试检查架构规则，比如「领域层不能依赖基础设施层」。
- **COLA**（阿里开源）：一套整洁架构脚手架，目录结构就按 adapter、app、domain、infrastructure 分层，国内不少团队在用。
- **Axon Framework**：DDD 加事件溯源（Event Sourcing）的重量级框架，适合真正需要事件溯源的场景，一般项目不要一上来就用。
- **Python**：`@dataclass(frozen=True)` 做值对象；`typing.Protocol` 定义仓储接口；《Architecture Patterns with Python》（又名 Cosmic Python）一书用的正是这套写法。

## 3.5.14 常见误区

1. **「DDD 就是分 domain、application、infrastructure 几个包」**。包名改了，类里还是 getter/setter，规则还在 Service 里，那只是换了个目录结构。DDD 的核心是**让对象守住规则**。
2. **「聚合越大越安全」**。恰恰相反。聚合越大，加载越慢，并发冲突越多。只把必须同时正确的东西放进去。
3. **「每张表一个仓储」**。仓储的粒度是聚合。`OrderLineRepository` 的存在，就意味着订单行可以绕过订单被修改。
4. **「领域对象里不能有任何框架注解」**。原则上领域层越干净越好，但为了用 JPA 在实体上加几个映射注解，很多团队也能接受。这是务实的折中，关键是**业务规则不能依赖框架**。
5. **「规则放进领域服务就是 DDD」**。领域服务应该很少。能放进聚合的规则，都应该放进聚合。
6. **「在聚合里直接发消息、直接调外部接口」**。聚合只记录事件，不负责发布；更不应该在聚合里调用远程服务。发布和调用是应用服务和基础设施的事。
7. **「所有模块都要用 DDD」**。增删改查为主的模块用 DDD，只会增加成本。

## 3.5.15 检查清单

- [ ] 我能列出这个聚合要守住的所有不变量吗？
- [ ] 聚合根有没有 public setter？外面能不能拿到内部集合直接修改？
- [ ] 每个修改方法是不是「先检查，再修改」，失败时不会留下改了一半的状态？
- [ ] 聚合之间是用 ID 引用的吗？
- [ ] 一个用例是不是只修改一个聚合？
- [ ] 领域事件是在保存成功后才发布的吗？
- [ ] 仓储的粒度是聚合，而不是表吗？
- [ ] 领域层能在不启动数据库和 Spring 的情况下测试吗？
- [ ] 应用服务里有没有混进业务判断（if 一大堆）？
- [ ] 领域服务的数量是不是越来越多、聚合越来越瘦？

## 3.5.16 练习题

**1.** 产品新增了一条规则：「虚拟商品（话费充值、会员卡）不能和实物商品放在同一个订单里」。这条规则该写在哪里？怎么写？

<details>
<summary>参考答案</summary>

这是订单聚合的不变量（它只需要订单自己的信息就能判断），应该写在 `Order.addItem` 里：

1. 给 `OrderLine`（或者 `addItem` 的参数）加上商品类型，比如 `ProductType.VIRTUAL / PHYSICAL`；
2. 在 `addItem` 里检查：如果订单里已经有商品，并且新商品的类型和已有商品不一样，抛出 `DomainException("虚拟商品和实物商品不能放在同一个订单里")`；
3. 补一条测试：先加实物、再加虚拟，应该被拒绝，而且订单里原来的商品不受影响。

不要把它写在应用服务或者 Controller 里，否则其他入口（比如「再来一单」「从购物车结算」）很容易漏掉。

</details>

**2.** 下单时要扣库存。同事建议把 `Stock`（库存）作为 `Order` 聚合的一部分，这样「下单」和「扣库存」在一个聚合里，一定一致。你怎么看？

<details>
<summary>参考答案</summary>

不建议。理由：

- **并发**：同一个商品的库存会被大量订单同时修改。如果库存属于订单聚合，每个订单都要锁住这个库存，秒杀时性能会非常差；而且一个库存对象不可能同时属于成千上万个订单聚合。
- **生命周期不同**：订单是一次性的，下完、付完、发货就结束了；库存是长期存在、被不断补货和扣减的。
- **职责不同**：库存有自己的规则（不能扣成负数、锁定与释放、补货），应该由自己的聚合守住。

正确做法：库存是一个独立的聚合（比如 `Stock`，每个商品一个）。下单时，应用服务先调用库存聚合「锁定库存」（或者通过责任链里的库存检查），再创建订单；或者订单创建后发布 `OrderPlaced` 事件，库存服务订阅后扣减，失败时再发补偿事件取消订单。具体选哪种，取决于对一致性的要求，可以参考第 2 章讲的分布式事务方案。

</details>

**3.** 下面的地址类，应该做成值对象还是实体？

```java
class Address {
    String province, city, district, detail, receiver, phone;
}
```

<details>
<summary>参考答案</summary>

在订单里，**收货地址应该是值对象**：订单关心的是「寄到哪里、给谁」这一组值，不关心「这是顾客地址簿里的第几个地址」。而且顾客以后修改了地址簿里的地址，已经下了的订单不应该跟着变（和价格快照是一个道理）。所以订单里保存的是一份不可变的地址快照。修改订单收货地址，就是整体替换成一个新的 `Address`。

但在「顾客地址簿」这个场景里，每条地址有自己的 ID，可以编辑、设为默认、删除，它是顾客聚合里的**实体**。

同一个概念在不同的上下文里可以是不同的积木，这很正常。

</details>

**4.** 下面这段应用服务代码有什么问题？

```java
@Transactional
public void pay(String orderId, long amount) {
    Order order = orders.findById(new OrderId(orderId)).orElseThrow();
    if (order.getStatus() != OrderStatus.PLACED) throw new BizException("状态不对");
    if (order.payable().cents() != amount) throw new BizException("金额不对");
    order.setStatus(OrderStatus.PAID);
    smsClient.send(order.getCustomerPhone(), "支付成功");
    orders.save(order);
}
```

<details>
<summary>参考答案</summary>

1. **业务规则写在了应用服务里**：状态检查、金额检查应该在 `Order.pay()` 里。现在这样写，其他入口（比如支付回调、后台补单）很可能漏掉这两个检查。
2. **用了 setter**：`setStatus` 让任何人都能把订单改成任意状态，聚合根形同虚设。
3. **在保存之前、事务提交之前就发了短信**：如果后面 `save` 失败或事务回滚，用户已经收到了「支付成功」的短信。应该由 `Order.pay()` 记下 `OrderPaid` 事件，保存后发布，短信服务用 `@TransactionalEventListener` 在事务提交后处理。
4. **订单里存了顾客手机号**（`getCustomerPhone`）：聚合之间应该用 ID 引用，手机号属于顾客聚合。发短信的订阅者可以根据 `customerId` 去查。

改好后的样子，就是本节代码里的 `OrderApplicationService.pay`：取出、`order.pay(amount)`、保存、发布事件，四行。

</details>

## 小结

- DDD 战术设计的核心只有一句话：**让对象自己守住自己的规则，外面只能通过有业务含义的方法来改它。**
- **值对象**（金额、ID）不可变、按值比较、自己保证合法；**实体**（订单行）有身份、可以变化。
- **聚合**是一组必须一起正确的对象，**聚合根**是唯一入口，守住所有不变量。聚合要小，彼此用 ID 引用，一个事务改一个聚合。
- **领域事件**由聚合记录，保存成功后由应用服务发布。
- **领域服务**放跨聚合的纯业务规则，要尽量少。
- **仓储**一次存取一整个聚合，接口在领域层。
- **应用服务**只编排，不写规则，是事务边界。
- 它不是银弹：增删改查为主的模块，用简单的写法就好。

下一节，我们把视角拉到一个模块的整体结构：Controller、应用服务、领域、仓储，各层到底该放什么；DTO 和校验放在哪；事务边界划在哪；并且用同一个需求，把贫血模型和充血模型的写法放在一起对比。

---

**上一节**：[3.4 什么时候用模式，什么时候 if-else 就够了](./04-when-to-use-patterns.md) ｜ **下一节**：[3.6 模块内部的分层：每一层放什么](./06-module-layers.md)
