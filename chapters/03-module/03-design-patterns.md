# 3.3 八个高频设计模式：全部用电商场景讲

> 📺 配套视频：[videos/ch03-03-design-patterns.mp4](../../videos/ch03-03-design-patterns.mp4) ｜ 💻 代码：[code/03-module/design-patterns](../../code/03-module/design-patterns/)

上一节讲的 SOLID 是「原则」，告诉你好代码应该长什么样。这一节讲的设计模式是「招式」，告诉你遇到某一类具体问题时，前人已经验证过的一种写法。

先打个比方。一个成熟的厨房里，有很多大家都懂的「固定做法」：

- **备几种锅底，客人点哪种就用哪种**：清汤、麻辣、番茄。做法不同，但上桌的流程一样。
- **出餐前过几道关**：配菜员看分量，厨师长尝味道，传菜员看摆盘，任何一关不过都退回去。
- **订单一来，喊一嗓子**：「三号桌点了鱼！」切配、炒锅、面点各自听到自己相关的部分就动手，下单的人不用一个个去通知。

这些做法没有人「发明」，是厨房里反复遇到同样的问题后，慢慢固定下来的。设计模式也是一样：它们是程序员几十年里反复遇到同样的问题后，总结出来的固定写法，有名字，大家一说就懂。

这一节挑了电商后端里**最常用的八个**，每一个都配一个真实的电商场景：

| 模式 | 电商场景 | 一句话 | 你可能已经在用的现成例子 |
| --- | --- | --- | --- |
| 策略 | 支付方式选择 | 同一件事有多种做法，运行时挑一种 | Spring 注入 `List<接口>` 或 `Map<String, 接口>` |
| 工厂 | 创建不同渠道的支付客户端 | 把「怎么造出来」集中到一处 | Spring 的 `BeanFactory`、`@Bean` 方法 |
| 模板方法 | 不同报表导出 | 流程骨架固定，子类只填空 | `JdbcTemplate`、`AbstractController` |
| 观察者 | 下单后通知 | 发生了一件事，关心的人自己来听 | Spring `ApplicationEvent` 和 `@EventListener` |
| 责任链 | 下单校验链 | 一串检查排成链，任何一环都能拦下 | Servlet `Filter`、Spring Security 过滤器链 |
| 状态机 | 订单状态流转 | 合法的状态变化写成一张表 | Spring StateMachine、Python `transitions` |
| 装饰器 | 优惠计算叠加 | 一层层包装，每层在结果上再加工 | Java IO 流、Python `@` 语法（有区别，后面讲） |
| 适配器 | 接入第三方物流 | 给别人的接口做个转接头 | Spring MVC 的 `HandlerAdapter`、SLF4J 桥接包 |

每个模式我都按同样的顺序讲，你读起来会很有节奏：

1. **厨房比喻**：先在脑子里有个画面。
2. **痛点**：不用它，代码会变成什么样。
3. **做法**：最小可运行的代码（Java 和 Python 功能一样，正文挑一种贴，另一种在代码目录里）。
4. **用过头会怎样**：过度设计的代价。这一条很重要，模式用错了比不用还糟。
5. **现成的例子**：Spring 和 Python 生态里，它已经藏在哪里了。

全部代码都不依赖中间件，单文件就能跑：

```bash
cd code/03-module/design-patterns/java && java StrategyDemo.java     # 其他七个同理
cd code/03-module/design-patterns/python && python run_all.py        # 一次跑完 8 个
```

---

## 3.3.1 策略模式：支付方式选择

**厨房比喻**：火锅店备了清汤、麻辣、番茄三种锅底。服务员只管问「您要哪种」，然后端对应的那锅上来。加一种「菌汤」锅底，只是多备一锅，点单流程完全不变。

**痛点**：收银台要支持支付宝、微信、花呗分期。最直觉的写法是这样：

```java
// 反例：所有支付方式挤在一个方法里
PayResult pay(String channel, String orderId, long amount) {
    if (channel.equals("ALIPAY")) {
        long fee = amount * 6 / 1000;
        // ... 拼支付宝参数、签名、跳转
    } else if (channel.equals("WECHAT")) {
        // ... 微信的另一套
    } else if (channel.startsWith("INSTALLMENT_")) {
        int periods = Integer.parseInt(channel.substring(12));
        // ... 分期费率、每期金额
    }
    // 明年再加银联、PayPal、数字人民币……
}
```

**不用会怎样**：两三种支付方式时，这样写完全没问题（下一节 3.4 会专门讲这一点）。问题在于支付渠道是电商里**变化最频繁**的部分之一：每个渠道各有几十行逻辑，每接一个新渠道都要改这个方法，改的时候一不小心就碰坏了别的渠道；测花呗分期的时候，要把支付宝和微信的代码也一起加载进来。

**做法**：把「一种支付方式」做成一个策略，它们长得一模一样（实现同一个接口）；收银台只负责「按名字挑一个」。

```java
interface PaymentStrategy {
    String channel();                              // 渠道名，用来挑选策略
    PayResult pay(String orderId, long amountCents);
}

static class InstallmentStrategy implements PaymentStrategy {
    private final int periods;
    public String channel() { return "INSTALLMENT_" + periods; }
    public PayResult pay(String orderId, long amount) {
        int ratePermille = switch (periods) { case 3 -> 23; case 6 -> 45; default -> 75; };
        long fee = amount * ratePermille / 1000;
        return new PayResult(channel(), amount + fee, fee, "分 " + periods + " 期");
    }
}

/** 收银台：只负责「按渠道名挑一个策略」，不知道任何一种支付的细节 */
static class Checkout {
    private final Map<String, PaymentStrategy> strategies;
    Checkout(List<PaymentStrategy> all) {
        // 在 Spring 里，这个 List 可以由容器自动注入所有 PaymentStrategy 实现
        this.strategies = all.stream().collect(toMap(PaymentStrategy::channel, identity()));
    }
    PayResult pay(String channel, String orderId, long amount) {
        PaymentStrategy s = strategies.get(channel);
        if (s == null) throw new IllegalArgumentException("不支持的支付方式：" + channel);
        return s.pay(orderId, amount);
    }
}
```

运行输出：

```
  ALIPAY          实付  99900 分，手续费  599 分 | 跳转支付宝收银台，订单 O1001
  INSTALLMENT_12  实付 107392 分，手续费 7492 分 | 分 12 期，每期 8950 分
  ✅ 不认识的渠道直接报错，而不是悄悄走默认分支
```

注意最后一行：**不认识的渠道要直接报错**。if-else 写法里，最后一个 `else` 经常被写成「默认走支付宝」，这种悄悄的默认值是线上事故的常见来源。

**用过头会怎样**：

- 只有两种做法、而且一年都不会变，也硬拆成接口加两个实现类加一个上下文类，读代码的人要跳三个文件才能看懂一个 `if`。
- 策略之间其实差别很小（比如只差一个费率数字），这时候用一张配置表（`Map<渠道, 费率>`）就够了，不需要一个渠道一个类。
- **Python 里**，一个没有状态、只有一个方法的策略，直接用函数就行，不必写类：

```python
FEE_RULES: dict[str, Callable[[int], int]] = {
    "ALIPAY": lambda amount: amount * 6 // 1000,
    "BALANCE": lambda amount: 0,          # 余额支付不收手续费
}
```

**现成的例子**：

- Spring 里，你写 `@Component class AlipayStrategy implements PaymentStrategy`，然后在收银台的构造函数里要一个 `List<PaymentStrategy>` 或 `Map<String, PaymentStrategy>`（key 是 Bean 名），Spring 会自动把所有实现都注入进来。这是 Spring 项目里最常见的策略模式写法。
- Java 的 `Comparator`：`list.sort(比较策略)`，排序算法不变，比较规则可换。
- Python 的 `sorted(items, key=...)`：`key` 就是一个函数形式的策略。

---

## 3.3.2 工厂模式：创建不同渠道的支付客户端

**厨房比喻**：后厨要用的高汤，不是每个厨师各自现熬，而是交给专门的「汤房」。你只说「来一份鸡汤」，汤房知道要用哪只鸡、熬几个小时、放什么料。哪天换了供应商，只有汤房要变。

**痛点**：上一个例子里的策略类只管「怎么付」，但真正调用支付宝，你需要一个 SDK 客户端，而它的创建很啰嗦：

- 支付宝要 `app_id`、私钥、网关地址，沙箱环境和生产环境的网关地址还不一样；
- 微信要商户号、API 密钥、证书路径，超时时间生产和测试不一样。

**不用会怎样**：每个用到客户端的地方都自己 `new`，这些参数和「沙箱还是生产」的判断就散落在几十个地方。某天支付宝换了网关域名，你要全局搜索替换，漏一处就是线上事故。

**做法**：把「怎么创建」集中到一个工厂里，调用方只说「我要哪个渠道的客户端」。这里用的是**注册表式工厂**：一个渠道名对应一个「创建函数」，新渠道只需要注册一行，工厂本身不用改。

```python
class PaymentClientFactory:
    def __init__(self) -> None:
        self._creators: dict[str, Callable[[PayConfig], PaymentClient]] = {}
        self.register("ALIPAY", lambda cfg: AlipayClient(
            "https://openapi.alipay.com" if cfg.env == "prod" else "https://openapi-sandbox.dl.alipaydev.com",
            cfg.get("alipay.app_id"), cfg.get("alipay.private_key")))
        self.register("WECHAT", lambda cfg: WechatPayClient(
            cfg.get("wechat.mch_id"), cfg.get("wechat.api_key"), cfg.get("wechat.cert_path"),
            3000 if cfg.env == "prod" else 10000))

    def register(self, channel: str, creator: Callable[[PayConfig], PaymentClient]) -> None:
        self._creators[channel] = creator

    def create(self, channel: str, cfg: PayConfig) -> PaymentClient:
        if channel not in self._creators:
            raise ValueError(f"没有这个渠道的客户端：{channel}")
        return self._creators[channel](cfg)
```

运行输出：

```
  [支付宝 https://openapi-sandbox.dl.alipaydev.com app=2021000001] 订单 O1 金额 9900
  [支付宝 https://openapi.alipay.com app=2021000001] 订单 O1 金额 9900
  ✅ 同一个渠道，开发环境自动用沙箱网关
  ✅ 新增银联：register 一行，工厂代码不改
  ✅ 配置缺失在创建时就报错：'缺少配置项：wechat.mch_id'
```

最后一行也值得一提：**配置缺失在创建时就报错**，而不是等到用户付款时才发现。工厂是做这种「启动期检查」的好地方。

**和策略的区别**：工厂管「怎么造出来」，策略管「造出来以后怎么干活」。两者经常一起出现：工厂造出客户端，策略拿着客户端去付款。

**用过头会怎样**：

- 一个类的构造函数只有一两个参数、全项目只在一处创建，你也给它配一个 `XxxFactory`，那就是凭空多了一层。
- 更夸张的是「工厂的工厂」：`PaymentClientFactoryProvider` 返回 `PaymentClientFactory`，再返回 `PaymentClient`。除非你在写框架，业务代码里几乎用不上。
- 在 Spring 项目里，**Spring 容器本身就是一个巨大的工厂**。大部分时候你写一个 `@Bean` 方法或者 `@Configuration` 类就够了，不用再手写工厂类。手写工厂的典型场景是：要创建的对象取决于**运行时的参数**（比如每个商户有自己的一套支付配置，多租户场景），这是 Spring 启动时没法预先知道的。

**现成的例子**：

- Spring 的 `BeanFactory` 和 `ApplicationContext`：你要一个 Bean，它负责创建、注入依赖、管理生命周期。
- Spring 的 `FactoryBean` 接口：MyBatis 的 `SqlSessionFactoryBean`、Feign 客户端，都是用它把复杂的创建过程藏起来。
- Java 的 `Calendar.getInstance()`、`List.of()`：静态工厂方法，调用方不关心具体返回哪个实现类。
- Python 的 `logging.getLogger(name)`：同名返回同一个对象，创建细节被藏在里面。

---

## 3.3.3 模板方法：不同报表导出

**厨房比喻**：所有炒菜都是「热锅、下油、爆香、下主料、调味、出锅」这个流程。厨师长把流程贴在墙上，每道菜只决定「爆香用什么」「主料是什么」「怎么调味」。新来的厨师只用填空，不会把出锅放到下油前面。

**痛点**：运营要各种报表：销售日报导出 CSV，库存预警导出 Markdown，对账单导出 Excel……每一种都是「查数据 → 过滤 → 写表头 → 逐行写 → 写汇总」。

**不用会怎样**：最常见的做法是复制粘贴：先写好一个销售日报，然后复制一份改成库存报表，再复制一份改成对账单。半年后有人发现「汇总行在没有数据时会报错」，要改五个地方，结果只改了三个。

**做法**：父类把流程骨架写在一个方法里，并且**不允许子类改这个方法**（Java 用 `final`）；流程中会变的几步，留成抽象方法让子类填；可以填也可以不填的几步，提供默认实现，叫做「钩子」。下面是精简后的节选（完整代码见 `TemplateMethodDemo.java`）：

```java
static abstract class ReportExporter {
    /** 模板方法：流程固定，final 保证子类改不了 */
    final String export() {
        List<Row> rows = fetchRows().stream().filter(this::include).toList();
        StringBuilder sb = new StringBuilder(header()).append('\n');
        rows.forEach(r -> sb.append(formatRow(r)).append('\n'));
        return sb.append(footer(rows)).toString();
    }

    abstract List<Row> fetchRows();          // 必填：数据从哪来
    abstract String header();                // 必填：表头
    abstract String formatRow(Row r);        // 必填：每一行怎么写

    boolean include(Row r) { return true; }                       // 钩子：默认全部保留
    String footer(List<Row> rows) { return "共 " + rows.size() + " 行"; }  // 钩子：默认汇总行
}
```

销售日报只需要填空，外加用钩子过滤掉零销量：

```java
static class SalesCsvReport extends ReportExporter {
    List<Row> fetchRows() { /* 查数据库 */ }
    String header() { return "sku,name,sales_cents"; }
    String formatRow(Row r) { return r.sku() + "," + r.name() + "," + r.value(); }
    @Override boolean include(Row r) { return r.value() > 0; }   // 只导出有销量的
    @Override String footer(List<Row> rows) { return "total," + rows.stream().mapToLong(Row::value).sum(); }
}
```

**用过头会怎样**：模板方法用的是**继承**，继承是最紧的一种耦合（子类知道父类的内部流程）。常见的坑有：

- 父类的骨架里有十几个钩子，子类要读完父类所有代码才知道该覆盖哪几个。
- 继承层次越来越深：`AbstractExporter` → `AbstractCsvExporter` → `AbstractDailyCsvExporter` → `SalesDailyCsvExporter`。改顶层一行，几十个子类的行为都变了。
- **替代方案**：如果「会变的部分」只有一两个，可以不用继承，改成把那一两步作为参数（策略或函数）传进去。比如 `export(fetchRows, formatRow)`。这就是「组合优于继承」。Python 里这种写法更自然。

**现成的例子**：

- Spring 的 `JdbcTemplate` 是最经典的例子。获取连接、创建语句、执行、遍历结果集、关闭资源、把 `SQLException` 翻译成 Spring 的异常，这些固定步骤全在 `JdbcTemplate` 里；你只需要传入 SQL 和一个 `RowMapper`（「每一行怎么变成对象」）。有意思的是，它没有让你继承它，而是用**回调**（`RowMapper`）来填空，这正是上面说的「组合版模板方法」。`RestTemplate`、`TransactionTemplate`、`RedisTemplate` 都是同一个思路。
- Servlet 的 `HttpServlet.service()`：按请求方法分发到 `doGet`、`doPost`，你只覆盖你需要的那几个。
- Python 的 `unittest.TestCase`：`setUp` → 测试方法 → `tearDown`，你只填这几个空。`socketserver.BaseRequestHandler` 也是。

---

## 3.3.4 观察者模式：下单后通知

**厨房比喻**：服务员下单后，不是挨个跑去找切配、炒锅、面点，而是把单子往出单口一放，喊一声「三号桌下单了」。谁的活谁听，下单的人不用知道有几个工位。明天加了一个甜品台，服务员的动作完全不用变。

**痛点**：下单成功后要做的事越来越多：发短信、加积分、通知仓库备货、更新推荐系统、给销售大屏推数据……

**不用会怎样**：

```java
// 反例：下单服务知道所有「下单后要做的事」
Order place(...) {
    orderRepo.save(order);
    smsService.send(...);          // 短信服务挂了，下单就失败了？
    pointsService.add(...);
    warehouseClient.notify(...);   // 仓库系统超时 3 秒，用户就多等 3 秒
    recommendClient.update(...);   // 推荐组的需求，凭什么要交易组来改代码？
}
```

三个问题：每加一件事都要改下单代码；任何一件事出错都会让下单失败；下单服务依赖了一大堆跟「下单」本身无关的东西（上一节讲的高耦合）。

**做法**：下单服务只**发布一个事件**：「订单已创建」。谁关心，谁就**订阅**这个事件。

```python
@dataclass(frozen=True)
class OrderPlaced:
    """事件：描述「已经发生的一件事」，用过去时命名"""
    order_id: str
    user_id: str
    amount_cents: int


class EventBus:
    def subscribe(self, name: str, listener: Listener) -> None:
        self._listeners[name] = listener

    def publish(self, event: OrderPlaced) -> None:
        for name, listener in self._listeners.items():
            try:
                listener(event)
            except Exception as ex:   # 一个订阅者出错，不影响其他订阅者，也不影响下单本身
                self.errors.append(f"{name}：{ex}")


class OrderService:
    def place(self, user_id: str, amount: int) -> str:
        ...                                  # 保存订单
        self.bus.publish(OrderPlaced(order_id, user_id, amount))
        return order_id
```

运行输出（第二单金额很大，仓库订阅者会超时）：

```
  🛒 订单 O2 已保存
    📱 短信：订单 O2 已创建
    🎁 积分 +20000
    ⚠️ 订阅者「仓库备货」出错，已记录，稍后重试：仓库系统超时
  ✅ 仓库系统超时，但订单照样成功，积分和推荐也照样处理了
```

**用过头会怎样**：观察者是这八个模式里**最容易被滥用**的一个，因为它太好用了：

- **流程看不见了**。下单之后到底发生了什么？你在 `OrderService` 里看不到，得全局搜索谁订阅了 `OrderPlaced`。如果订阅者又发布新事件，新事件又被别人订阅……排查一个 bug 要在十几个文件之间跳。
- **本该同步的事被拆成了事件**。「扣库存」如果失败，订单就不应该成功，它是下单的**一部分**，不是「下单后通知」。把它做成事件订阅者，就会出现「订单成功了但库存没扣」。判断标准：**这件事失败了，主流程要不要跟着失败？** 要，就直接调用；不要，才适合做成事件。
- **事务问题**。订阅者在事务提交之前就执行了，结果发了短信说「下单成功」，事务却回滚了。Spring 用 `@TransactionalEventListener`（默认在事务提交之后才执行）解决这个问题。
- **进程内事件不是消息队列**。上面的 `EventBus` 和 Spring 的 `ApplicationEvent` 都在**同一个进程的内存里**，服务重启时没处理完的事件就丢了。需要「保证一定送达」的场景，要用第 2 章讲的消息队列，再配合本地消息表或 Outbox 模式。

**现成的例子**：

- Spring 的 `ApplicationEventPublisher.publishEvent(event)` 加 `@EventListener`：就是上面这个 `EventBus`，Spring 帮你写好了。加上 `@Async` 变成异步执行，换成 `@TransactionalEventListener` 就能在事务提交后再执行。Spring Boot 启动过程中的 `ApplicationReadyEvent` 也是这套机制。
- 前端的 `addEventListener`，Java Swing 的各种 `Listener`。
- Python：Django 的 signals（`post_save` 等）、`blinker` 库（Flask 的信号就基于它）。
- 跨进程的「观察者」就是消息队列的发布订阅：Kafka、RabbitMQ 的 topic 和 exchange。思路一样，可靠性要求完全不同。

---

## 3.3.5 责任链：下单校验链

**厨房比喻**：一道菜出餐前要过三关：配菜员看分量，厨师长尝味道，传菜员看摆盘。任何一关不过，直接退回，后面的人就不用看了。今天来了一位过敏的客人，临时在中间加一关「检查过敏原」，其他三个人的工作方式完全不变。

**痛点**：下单前要过很多道检查：参数合法、用户不在黑名单、库存够、没超过限购、风控通过、优惠券可用……

**不用会怎样**：

```java
// 反例：一个函数里几十个 if-return
void validate(OrderRequest r) {
    if (r.quantity() <= 0) throw ...;
    if (blacklist.contains(r.userId())) throw ...;
    if (stockOf(r.sku()) < r.quantity()) throw ...;
    if (r.quantity() > 5) throw ...;
    // 双十一临时加 IP 限流，要插在第二个位置……
    // 风控组要加三条规则，跟我们抢着改这个文件……
}
```

函数越来越长，顺序调整要动整个函数，不同的人加的检查混在一起，单独测某一道检查很难。

**做法**：每道检查是一个「处理者」，排成一条链。每个处理者只做两个决定：拒绝，或者交给下一个。

```java
static abstract class Handler {
    private Handler next;

    Handler then(Handler next) {        // 方便链式组装：a.then(b).then(c)
        this.next = next;
        return next;
    }

    final CheckResult handle(OrderRequest req, List<String> trace) {
        trace.add(name());
        CheckResult r = check(req);
        if (!r.passed() || next == null) {
            return r;                   // 被拒绝，或者已经是最后一个：到此为止
        }
        return next.handle(req, trace);
    }

    abstract String name();
    abstract CheckResult check(OrderRequest req);
}

// 组装：顺序一目了然
Handler head = new ParamCheck();
head.then(new BlacklistCheck(...)).then(new StockCheck(...)).then(new PurchaseLimitCheck(5));
```

运行输出能清楚地看到「请求经过了哪几关，在哪一关被拦下」：

```
  u1 买 SKU-1 × 2：经过 参数 → 黑名单 → 库存 → 限购 → 通过
  bad-guy 买 SKU-1 × 1：经过 参数 → 黑名单 → 拒绝：账号存在风险，暂不能下单
  u1 买 SKU-2 × 3：经过 参数 → 黑名单 → 库存 → 拒绝：库存不足
```

**顺序有讲究**：便宜的、拦截率高的检查放前面。参数检查不用查任何东西，放第一；黑名单查一次缓存；库存要查数据库，放后面。这样大部分不合法的请求在前几关就被挡掉了，不会白白去查数据库。（练习题第 3 题会问你：限购和库存谁该在前？）

**用过头会怎样**：

- 只有三道固定的检查、从来不调整顺序，用三行 `if` 加一个私有方法就很清楚，不需要一套 Handler 抽象。
- 链太长、而且处理者之间偷偷通过一个共享的「上下文对象」传数据（前一个往里塞，后一个从里拿），那就又变回了一锅粥，只是分散在多个文件里。
- 链条断了不报错：某个处理者忘了调用下一个，后面的检查就悄悄被跳过了。上面的写法把「调用下一个」放在父类的 `final` 方法里，子类根本没机会忘，这是一个值得借鉴的细节。

**现成的例子**：

- Servlet 的 `Filter` 和 `FilterChain`：每个 Filter 里写 `chain.doFilter(request, response)` 交给下一个，不调就是拦截。字符编码、跨域、登录校验都是 Filter。
- Spring Security 本质就是一条长长的过滤器链（`SecurityFilterChain`），认证、授权、CSRF 各是一环。
- Spring MVC 的 `HandlerInterceptor`（`preHandle` 返回 `false` 就拦截）。
- Python：Django 和 Starlette/FastAPI 的 middleware，每个中间件调用 `call_next(request)` 交给下一个。

---

## 3.3.6 状态机：订单状态流转

**厨房比喻**：每张单子都挂在出单轨上，从左往右依次是「待做 → 在做 → 待传菜 → 已上桌」。一张单子不可能从「待做」直接跳到「已上桌」；已经退掉的单子，厨师也不会再去做。规则贴在墙上，谁都能看懂。

**痛点**：订单有「待付款、已付款、已发货、已完成、已取消」几种状态。最常见的写法是在每个操作里判断当前状态：

```java
// 反例：状态规则散落在每个方法里
void ship(Order o) {
    if (o.status != PAID) throw ...;      // 这里记得判断了
    o.status = SHIPPED;
}
void cancel(Order o) {
    if (o.status == SHIPPED || o.status == COMPLETED) throw ...;
    if (o.status == PAID) refund(o);      // 已付款的要退款
    o.status = CANCELLED;
}
void adminForceUpdate(Order o, Status s) {
    o.status = s;                         // 后台管理功能，谁都没判断
}
```

**不用会怎样**：状态少的时候还行。等加上「部分发货」「退货中」「退款中」「已关闭」，十几个方法里到处是 `if (status == ...)`，规则只存在于代码里，没有一个地方能一眼看清「订单到底能怎么变」。线上最典型的事故是：**已取消的订单被发货了**，或者**已退款的订单又被确认收货、又发了一次积分**。

**做法**：把「在什么状态下、发生什么事件、变成什么状态、顺带做什么」写成**一张表**，所有状态变化都必须查这张表。查不到就是非法操作，直接拒绝。

```java
static OrderStateMachine orderRules() {
    return new OrderStateMachine()
            .add(Status.CREATED, Event.PAY,     Status.PAID,      "扣减库存")
            .add(Status.CREATED, Event.CANCEL,  Status.CANCELLED, "释放锁定的库存")
            .add(Status.PAID,    Event.SHIP,    Status.SHIPPED,   "生成物流单")
            .add(Status.PAID,    Event.CANCEL,  Status.CANCELLED, "原路退款")
            .add(Status.SHIPPED, Event.CONFIRM, Status.COMPLETED, "发放积分");
}

Transition fire(Status current, Event e) {
    Transition t = table.getOrDefault(current, Map.of()).get(e);
    if (t == null) {
        throw new IllegalStateException("订单状态为 " + current + " 时不能执行 " + e);
    }
    return t;
}
```

这张表画出来就是下面这张图，**产品经理也能看懂**，可以直接拿来和需求对：

```mermaid
stateDiagram-v2
    [*] --> 待付款
    待付款 --> 已付款: 付款 / 扣减库存
    待付款 --> 已取消: 取消 / 释放库存
    已付款 --> 已发货: 发货 / 生成物流单
    已付款 --> 已取消: 取消 / 原路退款
    已发货 --> 已完成: 确认收货 / 发放积分
    已完成 --> [*]
    已取消 --> [*]
```

运行输出：

```
    待付款 --付款--> 已付款（扣减库存）
    已付款 --发货--> 已发货（生成物流单）
    已发货 --确认收货--> 已完成（发放积分）
  ✅ 被拒绝：订单状态为「已取消」时不能「发货」
  ✅ 已发货时，页面上只显示「确认收货」按钮
```

最后一行是个额外的好处：`allowed(当前状态)` 能直接告诉前端「现在可以做哪些操作」，按钮显示的逻辑和后端规则永远一致。

**为什么用「表」而不是教科书里的「状态模式」**：经典的 GoF 状态模式是**每个状态一个类**（`PaidState`、`ShippedState`……），每个类里实现 `pay()`、`ship()`、`cancel()`。它适合「每个状态下行为差别很大」的场景（比如游戏角色）。电商订单的特点是**状态多、事件多，但每次变化只是改个状态加一两个副作用**，用一张表更直观，也更容易和产品对需求。两种都对，选更直观的那个。

**用过头会怎样**：

- 只有「启用/禁用」两个状态的开关，也引入一个状态机框架，那就是杀鸡用牛刀。
- 引入了 Spring StateMachine 这种重量级框架，结果团队里没人熟悉它的配置方式、持久化方式和并发语义，出了问题没人能查。**大部分电商订单，自己写一张转移表（几十行代码）就够了。**
- 状态机只管「状态能不能变」，**不管并发**。两个请求同时把同一笔订单从「已付款」改成「已发货」和「已取消」，表都允许，结果取决于谁后写。数据库里还是要用乐观锁（`UPDATE ... SET status=? WHERE id=? AND status=?`）兜底。

**现成的例子**：

- Spring StateMachine（`spring-statemachine-core`）：用配置定义状态、事件、转移、守卫条件、动作，支持持久化和层级状态。适合流程复杂、需要可视化的场景（审批流、复杂售后）。
- 阿里开源的 COLA 框架里有一个很轻的状态机组件（`cola-component-statemachine`），也是表驱动、无状态的，思路和本节的代码一样。
- Python 的 `transitions` 库：`Machine(model=order, states=[...], transitions=[...])`，一行一条转移规则。
- 更重的流程引擎（Camunda、Flowable）是另一个量级，适合跨部门、需要人工审批的长流程，不要用来管订单状态。

---

## 3.3.7 装饰器模式：优惠计算叠加

**厨房比喻**：一碗素面是基础，加个荷包蛋是一层，加份牛肉是又一层，再浇一勺辣油又一层。每一层都不用知道下面有几层，只管在「已经做好的那碗」上再加点东西。加料的顺序还会影响结果：先浇辣油再放蛋，蛋上全是辣油。

**痛点**：一笔订单可能同时享受「满 300 减 40」「会员 95 折」「10 元券」，也可能只享受其中一两个。

**不用会怎样**：要么写一个巨大的 `calculate` 方法，里面一堆 `if (有满减) ... if (是会员) ... if (有券) ...`；要么为每种组合写一个类：`FullReductionAndMemberPrice`、`MemberAndCouponPrice`……三种优惠就有七种组合，再加一种优惠就翻倍。

**做法**：每种优惠是一层「包装」。它和被包装的对象**实现同一个接口**，内部持有一个被包装的对象，在它的结果上再加工一次。因为接口一样，所以可以一层套一层。

```java
static class FullReduction extends Discount {    // Discount 是持有 inner 的抽象父类
    private final long threshold, minus;

    public long price() {
        long p = inner.price();                      // 先拿到里面那一层的价格
        return p >= threshold ? p - minus : p;       // 在它的基础上再加工
    }
}

// 组装：从里到外，先满减、再会员折、最后用券
PriceCalculator a = new Coupon(new MemberDiscount(new FullReduction(base, 30000, 4000), 95), 1000);
```

运行输出：

```
  原价 32000 → 满300减40 → 会员95折 → 券10元        = 25600 分
  原价 32000 → 券10元 → 会员95折 → 满300减40        = 29450 分
  ✅ 先满减、再会员折、最后用券：320 → 280 → 266 → 256 元
  ✅ 换个顺序：320 → 310 → 294.5，不满 300，满减失效
```

**注意第二行**：同样三种优惠，换个顺序，用户多付了将近 40 元。这在真实电商里是**一定会被投诉的问题**。装饰器让「组合」变得很自由，但**顺序必须由业务规则定死**（比如统一按「店铺满减 → 平台满减 → 会员折扣 → 优惠券」），不能交给调用方随便套。

**用过头会怎样**：

- 包了七八层，出了问题要一层层往里拆才知道钱是在哪一层算错的。所以示例里每一层都实现了 `describe()`，能打印出完整的计算链路。真实项目里，优惠计算一定要能输出**明细**，给客服和对账用。
- 优惠规则之间有复杂的互斥关系（「用了这张券就不能享受会员价」），装饰器表达不了这种「横向」的约束。这时候通常需要一个专门的「优惠引擎」，先根据规则挑出能用的优惠组合，再按固定顺序计算。

### Python 的 `@装饰器` 语法和装饰器模式是一回事吗？

这是 Python 开发者最常问的问题。答案是：**思想相同，用途通常不同**。

Python 的 `@timed` 放在函数定义上面，等价于 `fn = timed(fn)`：用一个新函数把原函数包起来，调用方式不变，多做了点事。这确实是「包一层、加功能、接口不变」，和装饰器模式的思想一样。

```python
def timed(fn):
    """横切关注点：给任何函数加上耗时统计"""
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        start = time.perf_counter()
        try:
            return fn(*args, **kwargs)
        finally:
            wrapper.last_ms = (time.perf_counter() - start) * 1000
    wrapper.last_ms = 0.0
    return wrapper


@timed
def checkout_price(calc: PriceCalculator) -> int:
    return calc.price()


@functools.lru_cache(maxsize=1024)   # 标准库自带的 @装饰器：给函数加缓存
def shipping_fee(city: str) -> int:
    return 0 if city in ("上海", "杭州") else 800
```

区别在于：

| | Python `@` 语法 | 装饰器模式 |
| --- | --- | --- |
| 包的是什么 | 函数（或类） | 对象 |
| 什么时候包 | 定义函数的时候，**写死在代码里** | 运行时，**根据数据动态决定**包几层、什么顺序 |
| 典型用途 | 计时、日志、缓存、权限、重试，和业务无关的「横切关注点」 | 优惠叠加、数据流加工，**业务规则本身**的组合 |
| 例子 | `@lru_cache`、`@app.get("/")`、`@pytest.fixture` | 本节的优惠计算、Java 的 `new BufferedReader(new InputStreamReader(in))` |

一句话：**`@` 语法是 Python 提供的一个工具，可以用来实现装饰器模式，但大多数时候被用来做横切关注点。** 本节的优惠计算如果用 `@` 语法写，你就没办法根据订单动态决定用哪几种优惠了。顺便说一句，Java 里对应 `@` 语法用途的东西，是 Spring AOP 的切面（`@Transactional`、`@Cacheable` 都是）。

**现成的例子**：

- Java IO：`new BufferedReader(new InputStreamReader(new FileInputStream(f), UTF_8))`，每一层加一个功能（读字节 → 转字符 → 加缓冲）。
- Spring 的 `TransactionAwareDataSourceProxy`、`HttpServletRequestWrapper`（包一层请求，改改某个方法的返回值）。
- Python 的 `io.TextIOWrapper` 包装二进制流；`@functools.lru_cache`、`@property` 是 `@` 语法的例子。

---

## 3.3.8 适配器模式：接入第三方物流

**厨房比喻**：后厨的灶台都是统一规格的接口。新买了一口进口锅，锅底尺寸不一样，放不上去。你不会为了一口锅去改灶台，而是买一个转接圈垫在中间。

**痛点**：你的业务代码想用统一的方式下运单：`createShipment(包裹) → 运单号`。可第三方物流的 SDK 各有各的样子：

- 顺丰 SDK：参数是一个字典，重量单位是**千克**，返回嵌套结构 `{"success": true, "data": {"waybillNo": ...}}`；
- 京东物流 SDK：参数是它自己的 `JdWaybill` 对象，重量单位是**克**，失败时**不抛异常而是返回错误码**。

**不用会怎样**：业务代码里到处是 `if (物流 == 顺丰) { 克换千克; 拼字典; 取嵌套字段 } else if (物流 == 京东) { 构造 JdWaybill; 判断错误码 }`。第三方 SDK 升级一次，你的业务代码到处跟着改；单元测试也没法写，因为业务代码直接依赖了真实的 SDK。

**做法**：先定义**我们自己的接口**（业务只认这个），再给每家 SDK 写一个「转接头」，把对方的接口翻译成我们的接口。单位换算、结构转换、错误码转异常，全部在转接头里做完。

```java
static class JdAdapter implements ShippingProvider {
    private final JdLogisticsSdk sdk = new JdLogisticsSdk();

    public String createShipment(Parcel p) {
        JdLogisticsSdk.JdWaybill w = new JdLogisticsSdk.JdWaybill();
        w.bizOrderNo = p.orderId();
        w.receiverCity = p.toCity();
        w.grossWeight = p.weightGram();
        JdLogisticsSdk.JdResponse r = sdk.submit(w);
        if (r.code() != 0) {                       // 错误码 → 我们统一的异常
            throw new ShippingException("京东物流下单失败：" + r.msg());
        }
        return r.deliveryId();
    }
}
```

运行输出：

```
  顺丰 运单号 SF1500O88
  京东物流 运单号 JDO88
  ✅ 顺丰适配器把 1500 克换算成 1.5 千克，再把嵌套结果取出来
  京东物流 失败：京东物流下单失败：超出配送范围，换下一家
```

你会发现，这和上一节 SOLID 里的**依赖倒置**是一回事：业务定义接口（`ShippingProvider`），外部系统通过适配器来实现它。在 DDD 和六边形架构里，这类适配器有个专门的名字，叫**防腐层**（Anti-Corruption Layer），意思是「别让外部系统的概念和坏味道渗透到我们的业务代码里」。

**用过头会怎样**：

- 只接了一家物流、近期也不会接第二家，SDK 本身的接口也还算干净，硬加一层适配器只是多了一层转发。不过，**为了能写单元测试**而加一层接口，通常是值得的。
- 适配器里开始写业务逻辑（比如「重量超过 20 千克就换一家物流」），它就不再是一个单纯的转接头了。适配器只做**翻译**，决策放回业务层。
- 适配器层层嵌套：适配器 A 适配了适配器 B，B 又适配了 C。一般说明接口设计出了问题，应该回头看看自己的接口定义。

**装饰器、适配器、代理，怎么分？** 三者都是「包一层」，看它**改不改接口、加不加功能**：

| | 接口变不变 | 功能变不变 | 一句话 |
| --- | --- | --- | --- |
| 装饰器 | 不变 | 增加 | 同一个接口，多做点事 |
| 适配器 | **变** | 不变 | 把 A 接口翻译成 B 接口 |
| 代理 | 不变 | 不变（控制访问） | 替身：延迟加载、权限、远程调用 |

**现成的例子**：

- Spring MVC 的 `HandlerAdapter`：`DispatcherServlet` 只认一种调用方式，而你的处理器可能是 `@Controller` 方法、`HttpRequestHandler`、老式 `Controller` 接口，每种都有一个适配器把它们统一起来。
- SLF4J 的桥接包（`jcl-over-slf4j`、`log4j-over-slf4j`）：把别的日志框架的调用，适配到 SLF4J 上。
- Java 的 `Arrays.asList()`（数组适配成 List）、`InputStreamReader`（字节流适配成字符流）。
- Python 的 `io.TextIOWrapper`、`csv.DictReader`（把一行行的列表适配成字典）；各种「统一的云存储接口」库也都是适配器。

---

## 3.3.9 八个模式放在一起看

### 容易混淆的几对

| 这两个 | 很像的地方 | 关键区别 |
| --- | --- | --- |
| 策略 和 状态机 | 都是「根据某个值走不同的逻辑」 | 策略由**调用方**挑，挑完不变；状态机由**对象自己**根据事件切换，切换有规则 |
| 策略 和 模板方法 | 都是「把会变的部分抽出来」 | 策略用**组合**（换整个算法）；模板方法用**继承**（骨架固定，换其中几步） |
| 策略 和 工厂 | 经常一起出现 | 工厂负责「造出来」，策略负责「干活」 |
| 观察者 和 责任链 | 都是「一个请求，多个处理者」 | 观察者里**每个人都会收到**，互不影响；责任链里**任何一环都能拦下**，后面的就收不到了 |
| 装饰器 和 责任链 | 都是一个套一个 | 装饰器每一层**都会执行**并加工结果；责任链可能在中途**停下** |

### 优点和代价

| 模式 | 带来的好处 | 付出的代价 |
| --- | --- | --- |
| 策略 | 新增做法不改老代码，每种做法单独测试 | 类变多，读代码要跳文件 |
| 工厂 | 创建逻辑集中，环境差异和配置检查只写一次 | 多一层间接，Spring 项目里常常是多余的 |
| 模板方法 | 流程只写一次，子类不会写错顺序 | 继承耦合紧，层次深了很难改 |
| 观察者 | 主流程和附加动作解耦，附加动作失败不连累主流程 | 流程看不见，事务和可靠性要额外处理 |
| 责任链 | 每道检查独立，顺序可调，可插拔 | 链长了难调试，共享上下文容易变乱 |
| 状态机 | 规则集中、可视化，非法变化一律拒绝 | 要维护一张表，不管并发 |
| 装饰器 | 组合自由，不会类爆炸 | 层数多了难排查，顺序要人为定死 |
| 适配器 | 隔离外部系统，业务代码稳定、可测试 | 多一层翻译，要维护映射关系 |

### 什么时候该用：信号清单

看到下面这些信号，就该想想对应的模式了：

- 同一个 `switch` 或 `if-else`，**按「类型」分支**，而且每个分支都有十几行，新类型隔三差五就来一个 → **策略**
- 同样的「怎么创建」代码，在三个以上地方出现，或者创建要依赖环境、租户等**运行时参数** → **工厂**
- 几个类的方法**流程一模一样**，只有其中几步不同，而且你发现自己在复制粘贴 → **模板方法**（或者传函数）
- 一个方法里**主流程做完后**，跟着一长串「顺便通知某某」，而且这些事失败了**不应该**影响主流程 → **观察者**
- 一个方法开头有**一长串校验**，顺序经常调整、经常临时加一道 → **责任链**
- 代码里到处是 `if (status == ...)`，而且出过「不该发生的状态变化」的 bug → **状态机**
- 多种「加工规则」可以**自由组合叠加** → **装饰器**
- 要接入一个**接口风格和你的系统格格不入**的外部系统 → **适配器**

反过来，下面这些信号说明**先别用**：

- 分支只有两三个，一年都没变过。
- 你说不出「下一个变化会是什么」，只是觉得「将来可能会扩展」。
- 团队里其他人看不懂这个模式，而你下个月就要调走。

### 决策树：遇到一段让你难受的代码

```mermaid
flowchart TD
    A[一段代码让你难受] --> B{难受在哪?}
    B -->|按类型分很多支| C{每支逻辑多吗?<br/>新类型常来吗?}
    C -->|都是| C1[策略<br/>配合工厂或注入 Map]
    C -->|否| C2[保持 if-else<br/>或配置表]
    B -->|创建对象很啰嗦| D{创建依赖运行时参数?}
    D -->|是| D1[工厂]
    D -->|否| D2[交给 Spring 的 @Bean]
    B -->|几个类流程雷同| E[模板方法<br/>或者传函数]
    B -->|主流程后跟一串附带动作| F{附带动作失败<br/>主流程要失败吗?}
    F -->|要| F1[直接调用<br/>放在同一个事务里]
    F -->|不要| F2[观察者<br/>注意事务提交后再发]
    B -->|一长串前置校验| G[责任链]
    B -->|到处判断状态| H[状态机<br/>先自己写一张表]
    B -->|多种规则叠加| I[装饰器<br/>顺序由业务定死]
    B -->|外部接口很别扭| J[适配器]
```

## 3.3.10 常见误区

1. **「学了模式就要用上」**。模式是解决具体问题的，没有问题就没有模式。最好的代码通常是「刚刚好」的代码，下一节 3.4 会专门讲什么时候用 `if-else` 才是最好的选择。
2. **「类名里带上模式名」**。`PaymentStrategyFactoryImpl` 这样的名字说明你在想模式，而不是在想业务。好的名字是业务名：`Checkout`、`OrderStateMachine`、`JdAdapter`。读代码的人能从结构认出模式，不需要你写在名字里。
3. **「观察者用来解耦一切」**。把本该在一个事务里完成的步骤（扣库存、扣余额）拆成事件，会造成数据不一致。只有「失败了也不影响主流程」的事才适合做成事件。
4. **「状态机一定要用框架」**。大部分订单状态管理，一张转移表加几十行代码就够了，团队也更容易维护。
5. **「装饰器的顺序无所谓」**。在优惠计算里，顺序就是钱。
6. **「Python 的 @ 语法就是装饰器模式」**。思想相同，但 `@` 写死在定义处，多用于横切关注点；装饰器模式在运行时动态组合，多用于业务规则。
7. **「模式一定要按 GoF 的类图来写」**。在 Java 17 和 Python 里，很多模式用 lambda、函数、`record`、`dict` 写会短得多，效果一样。本节的工厂就用了「名字 → 创建函数」的字典，比经典的工厂类层次清爽很多。

## 3.3.11 检查清单

用一个模式之前，问自己：

- [ ] 我能说出**这个模式解决的是哪个具体的痛点**吗？（不是「可能会扩展」）
- [ ] 这个痛点**已经出现过**，或者马上会出现吗？（比如产品已经排期了下一个支付渠道）
- [ ] 不用模式的版本，代码量和可读性真的更差吗？
- [ ] 用了之后，新人能在 10 分钟内看懂吗？
- [ ] 框架里是不是**已经有现成的**？（Spring 事件、Filter、`JdbcTemplate`、`@Bean`）
- [ ] 观察者：附加动作失败时，主流程该不该跟着失败？事务提交后才执行吗？
- [ ] 状态机：并发修改有乐观锁兜底吗？
- [ ] 装饰器：叠加顺序由谁决定？能输出计算明细吗？
- [ ] 适配器：里面有没有混进业务决策？

## 3.3.12 练习题

**1.** 你们的电商平台要支持「货到付款」，它不需要跳转任何支付页面，下单后直接变成「待发货」。在本节策略模式的代码里，该怎么加？它会影响状态机吗？

<details>
<summary>参考答案</summary>

策略部分：新增一个 `CashOnDeliveryStrategy`，`channel()` 返回 `"COD"`，`pay()` 不调用任何第三方，直接返回手续费为 0 的结果。`Checkout` 不用改。

状态机部分：会影响。原来的规则是「待付款 → 付款 → 已付款 → 发货」，货到付款的订单没有「付款」这一步，应该允许「待付款 →（确认货到付款）→ 待发货」，而「付款」发生在签收时。所以需要在转移表里**新增事件和转移**，比如 `(CREATED, CONFIRM_COD) → PAID_ON_DELIVERY`、`(PAID_ON_DELIVERY, SHIP) → SHIPPED`。这正是表驱动状态机的好处：改动集中在一张表上，而且一眼能看出新流程有没有漏洞（比如「货到付款的订单取消时不需要退款」）。

</details>

**2.** 同事把「扣减库存」做成了 `OrderPlaced` 事件的一个订阅者，理由是「解耦」。这样有什么问题？

<details>
<summary>参考答案</summary>

扣减库存是下单的**必要组成部分**：库存不够，订单就不应该成功。做成事件订阅者后：

- 如果订阅者在事务提交后执行，那就可能出现「订单成功了，库存却扣失败了」，产生超卖。
- 如果订阅者同步执行且异常会往外抛，那它就不是「解耦」，只是把一次直接调用藏到了别处，读代码的人更难看懂。
- 本节的 `EventBus` 还会吞掉订阅者的异常，扣库存失败了下单照样成功。

正确的做法：扣库存直接在下单流程里调用（或者作为责任链中的一环先锁定库存），和创建订单放在同一个事务里（或用第 2 章讲的分布式事务方案）。发短信、加积分、更新推荐这类「失败了也可以稍后重试」的事，才适合做成事件。

</details>

**3.** 下单校验链现在的顺序是「参数 → 黑名单 → 库存 → 限购」。限购检查只需要比较请求里的数量和一个常量，库存检查要查数据库。你会调整顺序吗？为什么？

<details>
<summary>参考答案</summary>

会，把「限购」挪到「库存」前面。原则是**便宜的、拦截率高的检查放前面**。限购检查不需要任何 IO，一个超过限购的请求在第三关就会被挡下，不用再去查一次数据库。在秒杀这类大流量场景，这个顺序会直接影响数据库的压力。

注意，如果限购是「每人累计限购」（需要查这个用户历史买了多少），它也要查数据，这时候就要看哪个查询更便宜、哪个拦截率更高来排序了。

</details>

**4.** 优惠计算里，产品经理说「平台券和店铺券可以叠加，但会员价和平台券互斥，二选一取更便宜的」。只用装饰器模式能表达吗？你会怎么设计？

<details>
<summary>参考答案</summary>

单靠装饰器表达不了，因为装饰器每一层只看「里面那一层的结果」，不知道旁边还有哪些优惠，没法表达「互斥」「二选一」这种横向关系。

常见的设计分两步：

1. **选择阶段**：根据规则（互斥关系、叠加关系）枚举出所有合法的优惠组合，比如「店铺券 + 平台券」和「店铺券 + 会员价」两种。
2. **计算阶段**：对每种组合，按固定的顺序用装饰器（或一个按顺序执行的列表）算出最终价格，选最便宜的那个，并输出计算明细。

也就是说，装饰器依然有用，但它只负责「按顺序算」，「选哪些」要交给一个专门的规则模块。

</details>

**5.** 下面这段代码用了什么模式？它有什么问题？

```java
public class NotifyStrategyFactoryProvider {
    public NotifyStrategyFactory getFactory() { return new NotifyStrategyFactory(); }
}
public class NotifyStrategyFactory {
    public NotifyStrategy create() { return new SmsNotifyStrategy(); }
}
// 全项目只有 SmsNotifyStrategy 这一个实现
```

<details>
<summary>参考答案</summary>

名义上用了工厂和策略，实际上是**过度设计**：只有一个实现、没有任何运行时选择，Provider 和 Factory 都只是在转发 `new`。读代码的人要跳三个类才知道「哦，就是发短信」。

改进：直接注入一个 `SmsNotifier`（如果需要测试替身，就让它实现一个 `Notifier` 接口，交给 Spring 注入）。等到真的出现第二种通知方式、并且需要按运行时条件挑选时，再引入策略；等创建过程真的变复杂时，再引入工厂。

</details>

## 小结

- 设计模式是「招式」：遇到某类具体问题时，前人验证过的写法。它最大的价值之一是**词汇**：你说「这里用个责任链」，同事立刻明白你的结构。
- 八个模式各自解决一类痛点：策略管「多种做法」、工厂管「怎么创建」、模板方法管「流程雷同」、观察者管「附带动作」、责任链管「一串检查」、状态机管「状态变化」、装饰器管「规则叠加」、适配器管「外部接口」。
- 每个模式都有代价，**用过头比不用更糟**。判断标准永远是：痛点是不是真实存在、已经发生。
- 你每天都在用它们：`@EventListener`、`Filter`、`JdbcTemplate`、`HandlerAdapter`、Python 的 middleware 和 `@lru_cache`。认出它们，你读框架源码会轻松很多。

下一节，我们专门解决这一节反复提到的问题：**什么时候用模式，什么时候老老实实写 if-else 才是最好的**，并且完整演示一次「从 if-else 重构成策略」的过程。

---

**上一节**：[3.2 SOLID 五原则](./02-solid.md) ｜ **下一节**：[3.4 什么时候用模式，什么时候 if-else 就够了](./04-when-to-use-patterns.md)
