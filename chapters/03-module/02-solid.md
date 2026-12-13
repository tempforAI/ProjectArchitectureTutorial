# 3.2 SOLID 五原则：把「好代码」变成五条可以检查的规则

> 📺 配套视频：[videos/ch03-02-solid.mp4](../../videos/ch03-02-solid.mp4) ｜ 💻 代码：[code/03-module/solid](../../code/03-module/solid/)

学完这一节，你应该能回答：

1. SOLID 这五个字母分别代表什么？每一条用一句大白话怎么说？
2. 每一条原则**解决什么痛点**？不遵守会出什么事？
3. 每一条原则**用过头**会怎样？
4. Spring 和 Python 生态里，哪些你天天在用的东西就是这些原则的例子？
5. 面试被问到 SOLID，怎么用一个电商例子讲清楚，而不是背定义？

上一节讲了目标：**高内聚、低耦合**。但「高内聚」到底高到什么程度？「低耦合」具体怎么做？光靠感觉，每个人的标准都不一样。

SOLID 就是前人把这些感觉总结成的**五条可以检查的规则**。它是 Robert C. Martin（大家叫他 Bob 大叔）在 2000 年前后整理出来的，五条原则首字母拼起来正好是英文单词 SOLID（坚固的）。

| 字母 | 全称 | 中文 | 一句大白话 |
| --- | --- | --- | --- |
| **S** | Single Responsibility | 单一职责 | 一个类只有一个被修改的理由 |
| **O** | Open/Closed | 开闭 | 加新功能靠加新代码，不靠改旧代码 |
| **L** | Liskov Substitution | 里氏替换 | 子类要能无缝顶替父类，调用方不用特殊照顾 |
| **I** | Interface Segregation | 接口隔离 | 别逼一个类实现它用不上的方法 |
| **D** | Dependency Inversion | 依赖倒置 | 业务代码依赖接口，不依赖具体技术 |

下面每一条都按同样的顺序讲：**厨房比喻 → 电商痛点 → 反例代码 → 正例代码 → 不用会怎样 → 用过头会怎样 → 框架里的现成例子**。代码在 [code/03-module/solid](../../code/03-module/solid/)，每条原则一个 Java 文件、一个 Python 文件，可以直接运行。

---

## 3.2.1 S：单一职责原则

### 厨房比喻

凉菜师傅只管凉菜。如果让他同时管凉菜、收银、进货，那么：老板改了收银规则要找他，供应商换了也要找他，他切黄瓜时被叫去收银，黄瓜切到一半。**一个岗位只对一件事负责**，出了问题也知道该找谁。

### 原则

> 一个类应该只有**一个**被修改的理由。

注意是「被修改的理由」，不是「只能有一个方法」。一个 `TaxCalculator` 可以有十个方法（算增值税、算消费税、算跨境税），只要它们都因为「税务规则变了」才会改，它就是单一职责。

更准确的说法是 Bob 大叔后来的版本：**一个类应该只对一类人（一个角色）负责。** 财务、运营、运维是三类人，他们的需求不应该改同一个类。

### 电商痛点：开电子发票

订单完成后要开电子发票：算税、排版、存档。一个类全包了：

```java
static class BadInvoice {
    long tax(List<Line> lines) {                       // 理由 1：税务规则（财务管）
        return lines.stream().mapToLong(Line::amountCents).sum() * 6 / 100;
    }
    String render(String orderId, List<Line> lines) {  // 理由 2：展示样式（运营管）
        ...
    }
    void save(String orderId, List<Line> lines) {      // 理由 3：存储方式（运维管）
        disk.add("/invoices/" + orderId + ".txt => " + render(orderId, lines));
    }
}
```

某天运营要把发票改成 HTML 样式。改 `render` 的同事顺手把 `tax` 里的 `6` 改成了变量，忘了赋值……三拨人改同一个文件，任何一拨人的失误都会连累另外两拨。

### 正例：三个类，各管一件事

```java
static class TaxCalculator {                 // 只管算税：财务改规则只改这里
    long tax(List<Line> lines) { ... }
}

interface InvoiceFormatter {                 // 只管排版：要 HTML 就再加一个实现
    String format(String orderId, List<Line> lines, long tax);
}

static class InvoiceArchive {                // 只管存
    void store(String orderId, String content) { ... }
}

static class InvoiceService {                // 只管「开票流程」：先算税、再排版、再存
    String issue(String orderId, List<Line> lines) {
        String content = formatter.format(orderId, lines, tax.tax(lines));
        archive.store(orderId, content);
        return content;
    }
}
```

运行 `java SrpDemo.java`：

```
正例：税率、样式、存储各自独立变化
  ✅ 单独测算税：3200 分 × 6% = 192 分
  ✅ 换 HTML 样式只是换一个 Formatter，算税代码没动
  ✅ 两张发票都已存档
```

### 不用会怎样

- 改 A 功能，B 功能坏了（因为它们在同一个类里共享了某个字段或某段代码）。
- 多人同时改一个文件，代码冲突天天有。
- 类越来越大，最后变成 3.1 节说的上帝类。

### 用过头会怎样

把「单一职责」理解成「一个类只能有一个方法」，于是 `TaxCalculator` 被拆成 `VatCalculator`、`ConsumptionTaxCalculator`、`TaxRounder`、`TaxRateLoader`……它们总是**一起被修改**（税务规则一变，四个都要动），这就从「发散式变化」走到了另一个极端「霰弹式修改」。

判断标准还是那句：**会不会各自独立地变化？** 总是一起变的东西，就该待在一起。

### 框架里的现成例子

- **Spring 的分层注解**：`@Controller` 管 HTTP，`@Service` 管业务，`@Repository` 管数据库。这是单一职责在「层」这个粒度上的体现，3.6 节专门讲。
- **Spring MVC 的 `HttpMessageConverter`**：把「对象转 JSON」「对象转 XML」这些职责从 Controller 里拿出来，一个转换器只管一种格式。
- **Python 的 Django**：`models.py` 管数据、`forms.py` 管表单校验、`views.py` 管请求处理、`templates/` 管页面。

---

## 3.2.2 O：开闭原则

### 厨房比喻

厨房墙上的插座是**标准的**。新买一台咖啡机，插上就能用，不用请电工把墙拆了重新布线。插座「对新电器开放」，墙里的线路「对修改关闭」。

### 原则

> 软件实体应该**对扩展开放，对修改关闭**。

大白话：**加新功能时，尽量通过「加新代码」完成，而不是「改旧代码」。** 旧代码已经测试过、上线过、稳定运行过，每改一次就多一分风险。

### 电商痛点：积分活动

下单送积分。运营的活动一个月一个：

```java
static class BadPointsCalculator {
    long points(Order o) {
        long p = o.amountCents() / 100;   // 每消费 1 元得 1 分
        if (o.firstOrder()) p += 100;     // 新人首单 +100
        if (o.birthday()) p *= 2;         // 生日双倍
        // 下个月：周五会员日 +50？在这里再加一个 if。
        // 再下个月：大促三倍？再加一个 if。
        return p;
    }
}
```

这个方法每个月都被改一次。每次改都要回归测试所有旧活动；某次有人把「周五 +50」加在了「生日双倍」的前面，生日用户的积分就多了 50 分。

### 正例：活动 = 规则，加活动 = 加一个类

```java
interface PointsRule {
    long apply(Order order, long current);
}

static class BirthdayRule implements PointsRule {
    public long apply(Order o, long current) { return o.birthday() ? current * 2 : current; }
}

/** 新活动：只新增这个类 */
static class FridayRule implements PointsRule {
    public long apply(Order o, long current) { return "FRI".equals(o.day()) ? current + 50 : current; }
}

static class PointsCalculator {             // 对修改关闭：以后再也不用改它
    long points(Order o) {
        long p = 0;
        for (PointsRule r : rules) p = r.apply(o, p);
        return p;
    }
}
```

```
正例：活动 = 规则，加活动 = 加一个类
  ✅ 258 元 + 首单 100，生日翻倍 = 716 分
  ✅ 新增 FridayRule 后 = 766 分，PointsCalculator 没改一行
```

在 Spring 里还能更省事：每个规则类加上 `@Component`，`PointsCalculator` 的构造方法写 `List<PointsRule> rules`，Spring 会自动把所有规则都注入进来，加活动时连「注册」这一步都省了。规则的顺序可以用 `@Order(10)` 控制。

### 不用会怎样

- 核心类每次需求都被修改，越改越长，越改越怕。
- 每次上线都要回归测试所有旧功能。
- 多个需求同时改同一个方法，合并代码时冲突。

### 用过头会怎样

开闭原则最容易被滥用。**你不可能对所有变化都关闭**，到处预留扩展点的代价是：

- 代码里充满了只有一个实现的接口、永远不会被用到的钩子方法。
- 想搞懂一个简单功能，要在五层抽象之间跳来跳去。

Bob 大叔自己的建议是：**先写最简单的代码；当同一个地方第二次因为同一类需求被修改时，再把它改造成可扩展的。** 这叫「被第一颗子弹打中后，再穿防弹衣」。积分规则一个月改一次，值得；运费规则三年没变过，不值得。3.4 节会用一个完整的例子演示这个时机。

### 框架里的现成例子

- **Spring 的扩展点**：`HandlerInterceptor`（加一个拦截器不用改 DispatcherServlet）、`BeanPostProcessor`、`@EventListener`、注入 `List<SomeInterface>`。
- **Servlet Filter**：加一个过滤器（登录校验、日志、跨域）只需要新写一个 Filter 并注册，不用改已有的 Filter 和 Servlet。
- **Python**：Django 的 `MIDDLEWARE` 列表、pytest 的插件机制（`pluggy`）、Python 包的 `entry_points`（装一个包就能给别的程序加功能）。

---

## 3.2.3 L：里氏替换原则

### 厨房比喻

排班表上写着「炒锅岗：会炒菜的人」。今天炒锅师傅请假，派来一个替班的。替班的人**必须真的会炒菜**，而且炒出来的菜标准一样。如果派来的人一上灶就说「我只会煮面，炒菜不会」，整个出菜流程就卡住了。

### 原则

> 子类对象必须能够**替换**父类对象，而程序的行为不变。

这是 Barbara Liskov（一位图灵奖得主）在 1987 年提出的。大白话：**一个子类继承父类时，也继承了父类对外的所有承诺。** 父类说「我能退款」，子类就必须能退款；做不到，就不该继承它。

一个简单的检查方法：**调用方需不需要写 `if (x instanceof 某个子类)` 来特殊处理？** 需要，就多半违反了里氏替换。

### 电商痛点：售后退款

```java
static abstract class Payment {
    abstract String pay();
    abstract String refund();          // 父类的承诺：能原路退款
}

static class WechatPayment extends Payment { ... }    // 没问题

static class CashOnDeliveryPayment extends Payment {
    String refund() {
        throw new UnsupportedOperationException("货到付款不支持线上退款");
    }
}
```

货到付款的钱在快递员手里，根本没法原路退。可它继承了 `Payment`，只好抛异常。售后系统批量退款时：

```
💥 批量退款崩溃：货到付款不支持线上退款（O1 已退，O2 卡住，数据不一致）
```

更隐蔽的情况是子类不抛异常，而是**偷偷做了不一样的事**：比如退款方法什么都不做、直接返回成功。这种 bug 要等用户投诉才能发现。

### 正例：只承诺自己做得到的事

```java
interface Pay {
    String pay();
}

/** 「能原路退款」是一种额外的能力，单独成为一个接口 */
interface Refundable extends Pay {
    String refund();
}

record Wechat(String orderId, long amount) implements Refundable { ... }
record Alipay(String orderId, long amount) implements Refundable { ... }
record CashOnDelivery(String orderId, long amount) implements Pay { ... }   // 不承诺退款

static List<String> refundOnline(List<Refundable> payments) { ... }   // 编译器保证传不进货到付款
```

售后入口按能力分流：能原路退的走线上，其余转人工：

```
  ✅ refundOnline 只接收 Refundable，货到付款根本传不进来（编译期就拦住了）
    微信原路退回 100
    订单 O2 转人工：联系用户线下退款 200
  ✅ 售后流程不再崩溃，货到付款转线下处理
```

### 常见的违反方式

| 违反方式 | 例子 |
| --- | --- |
| 子类抛出父类没声明的异常 | 货到付款的 `refund()` 抛 `UnsupportedOperationException` |
| 子类要求更严格的输入 | 父类 `applyCoupon(amount)` 接受任意金额，子类要求「必须大于 100」 |
| 子类返回更宽松的结果 | 父类承诺返回值不为空，子类有时返回 `null` |
| 子类偷偷改变行为 | 父类 `save()` 会持久化，子类 `CacheOnlyRepository.save()` 只放内存，重启就丢 |

### 不用会怎样

- 调用方到处写 `instanceof` 判断，每加一个子类就要去改所有调用方（又违反了开闭原则）。
- 线上出现「只有某种支付方式、某种商品类型才会触发」的诡异 bug。

### 用过头会怎样

为了「绝对可替换」，把继承全部禁掉、所有能力都拆成接口，结果一个支付方式实现了七八个小接口。实际上：**能用组合（拥有一个对象）就别用继承（是一个对象）**，这是更实用的建议。继承只在「真的是一种」并且「父类的每个承诺子类都做得到」时才用。

### 框架里的现成例子

- **JDK 自己就违反过**：`Collections.unmodifiableList(list)` 返回的是 `List`，可你调用它的 `add()` 会抛 `UnsupportedOperationException`。很多人踩过这个坑。Java 后来的 `List.of()` 也一样。这说明里氏替换在真实世界里很难完美做到，**要做的是让违反的地方显而易见**（比如在文档里写清楚）。
- **经典教科书例子**：正方形继承长方形。长方形可以分别设置宽和高，正方形一设宽，高也变了。调用方 `rect.setWidth(5); rect.setHeight(4); assert rect.area() == 20` 对正方形就失败了。
- **Python 的 `collections.abc`**：`Mapping` 和 `MutableMapping` 分开，只读的映射不继承「能修改」的承诺，正是为了避免上面的问题。

---

## 3.2.4 I：接口隔离原则

### 厨房比喻

餐厅招聘广告写着：「招厨师：会切配、会炒菜、会做甜点、会修冰箱、会开叉车。」来应聘的面点师傅只会做甜点，为了拿到工作，只好在简历上假装会修冰箱。等冰箱真坏了，找他修，他只能说「我不会」，或者更糟，硬着头皮乱修一通。

### 原则

> 不应该强迫一个类依赖它用不上的方法。

大白话：**接口要小而专，不要大而全。** 一个「胖接口」会逼着实现它的类写一堆假实现，也会让依赖它的调用方以为自己什么都能用。

### 电商痛点：接入多家物流

```java
interface FatLogistics {
    String createWaybill(String orderId);          // 下运单
    String track(String waybill);                  // 查轨迹
    String declareCustoms(String orderId);         // 跨境报关
    double coldChainTemperature(String waybill);   // 冷链温度
}

static class BadCityCourier implements FatLogistics {
    ...
    public String declareCustoms(String orderId) { throw new UnsupportedOperationException("同城跑腿不能报关"); }
    public double coldChainTemperature(String waybill) { return 0; }   // 假数据！
}
```

同城跑腿既不能报关，也没有冷链。它被迫实现这两个方法，只能抛异常或返回假数据。第二种更危险：

```
反例：同城跑腿被迫实现报关和冷链
  冷链温度 = 0.0℃（假数据！冰淇淋可能已经化了）
```

调用方看到「0 度」，以为冷链正常，就把冰淇淋派给了跑腿小哥。

你可能注意到了，这个问题和上一条里氏替换很像。确实，**胖接口是违反里氏替换的最常见原因之一**：接口承诺太多，实现类做不到。

### 正例：按能力拆成几个小接口

```java
interface Shipping { String createWaybill(String orderId); String track(String waybill); }
interface CustomsCapable { String declareCustoms(String orderId); }
interface ColdChainCapable { double coldChainTemperature(String waybill); }

static class CityCourier implements Shipping { ... }                                   // 只实现做得到的
static class SfExpress implements Shipping, CustomsCapable, ColdChainCapable { ... }   // 能力全，多实现几个

/** 生鲜发货只依赖它需要的能力：既要能发货，又要有冷链 */
static <T extends Shipping & ColdChainCapable> String shipFreshFood(T carrier, String orderId) { ... }
```

现在想把同城跑腿传给 `shipFreshFood`，**编译都过不了**。

### 怎么拆接口：按「谁在用」来拆

拆接口的依据不是「实现方能做什么」，而是「**调用方需要什么**」：

- 订单详情页只需要 `track`，它就只依赖一个 `Trackable`。
- 跨境清关服务只需要 `declareCustoms`，它就只依赖 `CustomsCapable`。

每个调用方只看到它需要的那一小块，实现方的变化（比如顺丰新增了「预约上门取件」）不会影响到不关心它的调用方。

### 不用会怎样

- 实现类里一堆 `throw new UnsupportedOperationException()` 和 `return null`。
- 改接口里一个方法，几十个实现类都要跟着改，哪怕它们根本不用这个方法。
- 调用方误以为某个能力可用，运行时才出错。

### 用过头会怎样

每个方法一个接口，一个类实现十几个接口，读代码的人要拼起来才知道它到底能干什么。经验是：**总是一起被使用的方法，放在同一个接口里**。`createWaybill` 和 `track` 几乎总是一起用，就没必要拆开。

### 框架里的现成例子

- **Spring Data 的仓储接口层次**：`Repository`（标记接口）→ `CrudRepository`（增删改查）→ `PagingAndSortingRepository`（分页排序）。你只需要增删改查，就只继承 `CrudRepository`，不会被逼着支持分页。
- **Spring 的 Bean 生命周期接口**：`InitializingBean`、`DisposableBean`、`BeanNameAware`、`ApplicationContextAware`，每个只有一个方法，需要哪个实现哪个。
- **Python 的 `collections.abc`**：`Sized`（只要 `__len__`）、`Iterable`（只要 `__iter__`）、`Container`（只要 `__contains__`）。一个类只实现了 `__len__`，它就是 `Sized`，不会被要求支持迭代。

---

## 3.2.5 D：依赖倒置原则

### 厨房比喻

厨房的灶台接的是**国家标准的燃气接口**，而不是某家燃气公司的专用管道。燃气公司换了，只要新公司的管子符合国标，接上就能用。

关键在于：**标准是厨房（用的人）定的，燃气公司（提供的人）来适配。** 而不是反过来，厨房为了某家燃气公司改造灶台。

### 原则

> 1. 高层模块不应该依赖低层模块，两者都应该依赖抽象。
> 2. 抽象不应该依赖细节，细节应该依赖抽象。

翻译一下：

- **高层模块**：业务逻辑，比如「跨境商品定价」。
- **低层模块**：技术细节，比如「某银行的汇率 SDK」「MySQL」「Redis」「短信网关」。
- **依赖抽象**：业务代码只认一个接口，比如 `ExchangeRateProvider`。
- **「倒置」在哪里**：本来是业务依赖技术（箭头从业务指向 SDK），现在是业务定义接口、技术去实现接口（箭头从 SDK 指向业务定义的接口）。**依赖的方向倒过来了。**

```mermaid
flowchart LR
    subgraph 倒置之前
        A1[跨境定价服务] --> B1[某银行汇率 SDK]
    end
    subgraph 倒置之后
        A2[跨境定价服务] --> I2[[ExchangeRateProvider<br/>由业务定义]]
        B2[银行汇率实现] -.实现.-> I2
        C2[固定汇率实现] -.实现.-> I2
    end
```

### 电商痛点：汇率换算

```java
static class BadPriceService {
    private final BankRateSdk sdk = new BankRateSdk();   // 业务里直接 new 低层 SDK

    long cnyPriceCents(long usdCents) {
        BigDecimal rate = new BigDecimal(sdk.queryRate("USD/CNY", "SECRET-KEY"));
        return BigDecimal.valueOf(usdCents).multiply(rate)...;
    }
}
```

问题：

- 想测一下「换算加四舍五入」对不对，必须真的联网调用银行接口，还要有密钥。
- 银行接口超时，定价服务就跟着超时。
- 换一家银行，要改定价服务的代码。
- 业务代码里混着 `"USD/CNY"` 这种银行 SDK 的参数格式，业务被技术细节「污染」了。

### 正例：业务定义接口，技术去实现

```java
/** 由「价格业务」定义的接口，说的是业务语言 */
interface ExchangeRateProvider {
    BigDecimal rate(String from, String to);
}

static class CrossBorderPriceService {
    private final ExchangeRateProvider rates;          // 只认接口
    CrossBorderPriceService(ExchangeRateProvider rates) { this.rates = rates; }
    long cnyPriceCents(long usdCents) { ... rates.rate("USD", "CNY") ... }
}

static class BankRateProvider implements ExchangeRateProvider { ... }       // 对接银行
record FixedRateProvider(BigDecimal value) implements ExchangeRateProvider { ... }  // 测试 / 兜底
```

```
正例：测试时注入固定汇率，不联网、结果可预期
  ✅ 19.99 美元 × 7.00 = 139.93 元
  ✅ 测试过程没有联网
  ✅ 生产环境注入银行实现：19.99 × 7.1234 ≈ 142.40 元
```

注意两个细节：

1. **接口放在业务这一侧**。在真实项目里，`ExchangeRateProvider` 应该放在 `pricing` 包（业务包），而 `BankRateProvider` 放在 `infrastructure` 包（技术包）。是技术包依赖业务包，不是反过来。2.4 节的六边形架构、3.5 节的仓储、3.6 节的分层，都是这个思想。
2. **接口说业务的语言**：`rate("USD", "CNY")`，而不是 `queryRate(String pair, String apiKey)`。密钥、参数格式这些技术细节被关在 `BankRateProvider` 里。

### 依赖倒置、依赖注入、控制反转，有什么区别？

这三个词经常被混用，分清楚：

| 名词 | 是什么 | 一句话 |
| --- | --- | --- |
| **依赖倒置**（DIP） | 一条**设计原则** | 业务依赖接口，接口由业务定义 |
| **依赖注入**（DI） | 一种**实现手法** | 依赖从构造方法或参数传进来，而不是在内部 new |
| **控制反转**（IoC） | 一种**框架机制** | 对象由容器（比如 Spring）创建和组装，而不是你自己 new |

关系是：遵循依赖倒置原则来设计，用依赖注入的手法来实现，再交给 IoC 容器自动完成组装。

### 不用会怎样

- 单元测试必须连数据库、连网络，跑得慢、经常失败。
- 换一个技术选型（MySQL 换 PostgreSQL、阿里云短信换腾讯云短信）要改业务代码。
- 业务代码里充斥着技术细节，读起来分不清哪些是业务规则、哪些是 SDK 的用法。

### 用过头会怎样

给**每一个**依赖都抽接口，包括那些永远不会被替换、测试时也不需要替换的东西：

```java
interface StringUtilsInterface { ... }       // 没必要
interface PriceCalculatorInterface { ... }   // 纯计算，没有外部依赖，没必要
```

经验法则：**只对「跨越边界」的依赖做倒置**，也就是数据库、外部 HTTP 服务、消息队列、文件系统、时钟、随机数。纯计算的类直接 new 就好。

### 框架里的现成例子

- **Spring 的 IoC 容器**：整个 Spring 就是为依赖倒置和依赖注入服务的。
- **Spring 的 `PlatformTransactionManager`**：你的 `@Transactional` 业务代码只依赖这个接口，底下是 JDBC（`DataSourceTransactionManager`）、JPA（`JpaTransactionManager`）还是分布式事务，业务不关心。
- **JDBC 的 `DataSource`、`Connection`**：Java 定义接口，MySQL、PostgreSQL 的驱动去实现。
- **Python 的 DB-API（PEP 249）**：规定了 `connect()`、`cursor()`、`execute()` 这套接口，`sqlite3`、`psycopg`、`pymysql` 都遵守它。
- **Python 的 `logging.Handler`**：业务代码只调用 `logger.info()`，日志写到文件、控制台还是远程服务器，由配置决定。
- **FastAPI 的 `Depends`**：路由函数声明依赖，测试时用 `app.dependency_overrides` 换成假的。

---

## 3.2.6 五条原则放在一起看

### 它们之间的关系

五条原则不是孤立的，它们互相支撑：

```mermaid
flowchart TD
    S[S 单一职责<br/>先把职责分清] --> O[O 开闭<br/>变化点可以扩展]
    I[I 接口隔离<br/>接口小而专] --> L[L 里氏替换<br/>实现类守承诺]
    D[D 依赖倒置<br/>业务依赖接口] --> O
    L --> O
    O --> G[目标：高内聚、低耦合<br/>改一处不牵连别处]
```

- **S** 让每个类只有一个变化原因，这是一切的起点。
- **I** 让接口小，实现类才不会被逼着违反 **L**。
- **L** 保证子类可以放心替换，**O** 的「加一个新实现」才不会出事。
- **D** 让业务依赖接口，**O** 的扩展才有地方插进去。
- 最后都是为了 3.1 节的目标：**高内聚、低耦合**。

### 优点和代价

| 原则 | 不遵守的痛 | 遵守的收益 | 用过头的代价 | 什么时候值得认真对待 |
| --- | --- | --- | --- | --- |
| S | 一个类被多拨人反复改，改 A 坏 B | 每个类小而清楚，改动范围可控 | 类爆炸，一件事被拆散到多处 | 一个文件被不同需求反复修改时 |
| O | 核心代码每次需求都要改，每次都要全量回归 | 加功能 = 加类，旧代码不动 | 到处是没用的扩展点和接口 | 同一个地方第二次因同类需求修改时 |
| L | 调用方到处 `instanceof`，诡异的运行时异常 | 子类可放心替换，多态真正好用 | 为了绝对可替换，拆出一堆小接口 | 设计继承体系、公共接口时 |
| I | 实现类里一堆空实现、假数据 | 调用方只看到需要的，实现方不被绑架 | 接口碎片化，读代码要拼图 | 一个接口有多种能力差异很大的实现时 |
| D | 测试要连库连网，换技术要改业务 | 业务可独立测试，技术可替换 | 给每个类都配一个接口 | 依赖跨越边界时（数据库、外部服务、消息队列） |

### 什么时候该较真，什么时候可以放松

**该较真的信号**：

- [ ] 这是一个**核心业务模块**（订单、支付、库存），会存在很多年、被很多人改。
- [ ] 这块代码**经常变**，每个月都有新需求。
- [ ] 你写的是一个**公共库或者平台接口**，别人会基于它扩展。
- [ ] 单元测试写不出来，或者跑一次要几分钟。

**可以放松的情况**：

- 一次性的数据迁移脚本、运营临时要的报表导出。
- 原型验证，还不知道这个功能会不会留下来。
- 团队只有一两个人、代码量几千行的小项目。
- 某块代码一年都没改过。

```mermaid
flowchart TD
    A[写一块新代码] --> B{会长期存在、<br/>多人维护吗?}
    B -- 否 --> C[写清楚就行<br/>不必刻意套原则]
    B -- 是 --> D{和数据库、外部服务、<br/>消息队列打交道吗?}
    D -- 是 --> E[D：依赖接口<br/>从构造方法注入]
    D -- 否 --> F{一个类会因为<br/>不同的人/需求被修改吗?}
    E --> F
    F -- 是 --> G[S：按职责拆开]
    F -- 否 --> H{同一处已经因为<br/>同类需求改过两次?}
    G --> H
    H -- 是 --> I[O：抽出扩展点<br/>加功能 = 加类]
    H -- 否 --> J[先保持简单<br/>等第二颗子弹]
    I --> K{设计了继承或接口?}
    K -- 是 --> L[检查 L 和 I：<br/>子类守承诺、接口够小]
```

---

## 3.2.7 常见误区

### 误区一：SOLID 是要背的定义

面试时背出「单一职责原则是指一个类应该只有一个引起它变化的原因」没什么用。能讲清楚「我们的发票类以前同时管算税和排版，运营改样式时把税率改坏了，后来拆成了三个类」，才说明你真的理解。**原则是用来解释经验的，不是用来背的。**

### 误区二：遵守的原则越多越好

SOLID 是**手段**，不是目标。目标是「代码好改、好测、好懂」。如果为了遵守开闭原则，把一个三行的 if-else 变成了一个接口加三个实现类加一个工厂，代码反而更难懂了，那就是本末倒置。

### 误区三：依赖倒置 = 每个类都写一个接口

前面说过，只对「跨越边界」的依赖做倒置。`OrderService` 配一个 `OrderServiceImpl`，而且永远只有这一个实现，这不叫依赖倒置，这叫多写一个文件。（在 Spring 早期，因为 JDK 动态代理只能代理接口，大家才习惯这样写；现在 Spring 默认用 CGLIB 代理类，已经没有这个必要了。）

### 误区四：继承是复用代码的好办法

很多违反里氏替换的代码，都来自「我想复用父类的几个方法，所以继承它」。继承表达的是「**是一种**」的关系，而且会继承父类**所有**的承诺。只想复用代码时，用**组合**：在类里持有一个对象，调用它的方法。

### 误区五：原则之间不会冲突

会。为了单一职责拆出很多类，可能让代码更难读；为了接口隔离拆出很多小接口，可能让实现类的声明很长。这时候要回到目标上做取舍：**哪种写法让下一个改这段代码的人更轻松？**

---

## 3.2.8 检查清单

Code Review 时可以对照着问：

- [ ] **S**：这个类会因为几种不同的原因被修改？能不能用一句不带「和」的话说清楚它干什么？
- [ ] **O**：这次需求是不是又在改同一个 if-else？是第几次了？要不要抽出扩展点？
- [ ] **L**：子类有没有抛出父类没声明的异常？有没有返回假数据、空实现？调用方有没有 `instanceof` 判断？
- [ ] **I**：实现类里有没有 `throw new UnsupportedOperationException()` 或者什么都不做的方法？
- [ ] **D**：业务类里有没有直接 new 数据库连接、HTTP 客户端、SDK？接口是放在业务包里还是技术包里？
- [ ] **反向检查**：有没有只有一个实现、也不需要在测试里替换的接口？有没有为了「以后可能」而加的扩展点？

---

## 练习

1. **识别练习**：下面的代码违反了哪条原则？怎么改？

   ```java
   class ProductService {
       private final MySqlProductDao dao = new MySqlProductDao();
       private final AliyunOssClient oss = new AliyunOssClient("key", "secret");
       Product create(String name, byte[] image) {
           String url = oss.upload(image);
           return dao.insert(name, url);
       }
   }
   ```

2. **里氏替换练习**：电商里有「普通商品」和「虚拟商品」（话费充值卡）。有人写了 `class VirtualProduct extends Product`，并重写了 `getWeightGram()` 返回 0、`ship()` 抛异常。这会带来什么问题？你会怎么设计？

3. **开闭练习**：在 `OcpDemo` 里，规则的**顺序**会影响结果（先加 50 再翻倍，和先翻倍再加 50，结果不同）。请设计一种方式，让运营可以在配置里调整规则顺序，并且 Java 和 Python 各实现一份。

4. **接口隔离练习**：一个 `MerchantBackend` 接口有 `listProducts`、`updatePrice`、`exportFinanceReport`、`manageStaff`、`configurePrinter` 五个方法。自营店、第三方小店、供应商门户三种后台都实现它。请按「调用方需要什么」重新拆分。

5. **思考题**：有人说「SOLID 只适合面向对象语言，Python 是动态语言，用不着」。你同意吗？用本节的 Python 代码说明你的观点。

<details>
<summary>练习 1 参考答案</summary>

主要违反了 **D（依赖倒置）**：业务类直接 new 了 `MySqlProductDao` 和 `AliyunOssClient`，还把密钥写在业务代码里。测试时必须连 MySQL 和阿里云 OSS。

也有一点违反 **S**：「商品怎么存」「图片存在哪」这两种技术细节的变化，都会导致 `ProductService` 被修改。

改法：

```java
interface ProductRepository { Product insert(String name, String imageUrl); }
interface ImageStorage { String upload(byte[] image); }   // 说业务语言，不说 OSS

class ProductService {
    private final ProductRepository repo;
    private final ImageStorage images;
    ProductService(ProductRepository repo, ImageStorage images) { ... }
    Product create(String name, byte[] image) {
        return repo.insert(name, images.upload(image));
    }
}
// 基础设施层：MySqlProductRepository、AliyunOssImageStorage（密钥从配置读取）
// 测试：InMemoryProductRepository、FakeImageStorage
```

</details>

<details>
<summary>练习 2 参考答案</summary>

问题：

- 计算运费的代码按重量算，虚拟商品返回 0 克，运费变成 0，看起来没问题，但如果运费有「首重」规则，结果就错了。
- 订单发货流程对所有商品调用 `ship()`，遇到充值卡就崩溃。这和本节货到付款的例子一模一样。

设计：把「需要物流」变成一种能力，而不是所有商品都有的承诺。

```java
interface Product { String sku(); long price(); }
interface PhysicalProduct extends Product { int weightGram(); }      // 实物：有重量，要发快递
interface VirtualProduct extends Product { String deliverCode(); }   // 虚拟：发卡密
```

订单里的商品按类型分流：实物走物流，虚拟走自动发卡。运费计算只接收 `PhysicalProduct`。

</details>

<details>
<summary>练习 3 参考思路</summary>

- 给每条规则一个名字（比如 `"base"`、`"first_order"`、`"birthday"`、`"friday"`），用一个 `Map<String, PointsRule>` 登记所有规则。
- 配置里写一个有序列表：`points.rules = base,first_order,friday,birthday`。
- `PointsCalculator` 启动时按配置的顺序从 Map 里取出规则。
- 在 Spring 里可以用 `@Component("friday")` 给规则命名，Spring 会自动注入 `Map<String, PointsRule>`；Python 里可以用一个装饰器 `@register("friday")` 把类登记到字典里。

这样运营调顺序只改配置，加新规则只加类，`PointsCalculator` 永远不用改。

</details>

<details>
<summary>练习 4 参考答案</summary>

按调用方拆：

- 商品管理页面需要 `ProductCatalog`：`listProducts`、`updatePrice`
- 财务对账需要 `FinanceReporting`：`exportFinanceReport`
- 店铺设置需要 `StaffManagement`：`manageStaff`
- 打印小票需要 `PrinterSettings`：`configurePrinter`

自营店四个都实现；第三方小店可能没有 `StaffManagement`（只有店主一个人）；供应商门户只实现 `ProductCatalog` 和 `FinanceReporting`。每个页面只依赖自己用的那个小接口。

</details>

<details>
<summary>练习 5 参考思路</summary>

不同意。SOLID 的核心是「职责划分」和「依赖方向」，和语言是不是动态的没有关系：

- **S**：Python 的类和模块一样会变成上帝类。
- **O**：`ocp.py` 里的规则列表，在 Python 里同样让「加活动 = 加类」。
- **L**：`lsp.py` 的货到付款，在 Python 里同样会在运行时崩溃，而且因为没有编译检查，**更晚才被发现**。
- **I**：Python 用 `Protocol` 表达小接口，配合 mypy 能在 CI 里发现问题。
- **D**：`dip.py` 里注入固定汇率，让测试不用联网，这在 Python 里同样重要。

区别只是：Java 靠编译器强制，Python 靠类型检查工具（mypy、pyright）和测试来保证。动态语言反而更需要这些原则，因为错误会更晚暴露。

</details>

---

## 本节小结

1. **S 单一职责**：一个类只有一个被修改的理由。判断依据是「会不会各自独立地变化」。
2. **O 开闭**：加功能靠加新类，不靠改旧代码。但别过早预留扩展点，**等第二颗子弹**。
3. **L 里氏替换**：子类要守住父类的所有承诺。做不到就别继承，把那个能力拆成单独的接口。
4. **I 接口隔离**：接口按「调用方需要什么」来拆，小而专。胖接口是违反 L 的常见原因。
5. **D 依赖倒置**：业务定义接口，技术去实现。只对跨越边界的依赖（数据库、外部服务）这样做。
6. 五条原则都服务于同一个目标：**高内聚、低耦合**。它们是手段，不是目标，用过头同样有代价。

---

**上一节**：[3.1 什么是好代码：高内聚、低耦合](./01-cohesion-coupling.md) ｜ **下一节**：[3.3 八个高频设计模式](./03-design-patterns.md)
