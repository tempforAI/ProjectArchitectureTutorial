# 3.1 什么是好代码：高内聚、低耦合

> 📺 配套视频：[videos/ch03-01-cohesion-coupling.mp4](../../videos/ch03-01-cohesion-coupling.mp4) ｜ 💻 代码：[code/03-module/cohesion-coupling](../../code/03-module/cohesion-coupling/)

学完这一节，你应该能回答：

1. 「高内聚、低耦合」这六个字，用大白话怎么说？
2. 一段代码「内聚差」「耦合高」，具体会在哪些地方让你难受？
3. 怎么把一个什么都管的「上帝类」一步步拆成职责清晰的几个类？
4. 拆到什么程度算够？拆过头了是什么样子？
5. 有哪些工具能帮你「量」出内聚和耦合，而不是全凭感觉？

这一节是整个第 3 章的地基。后面的 SOLID、设计模式、DDD、分层，说到底都是在用不同的手段追求同一个目标：**相关的东西放一起，不相关的东西少来往。**

---

## 3.1.1 先打个比方：乱糟糟的厨房 vs 分好工位的厨房

还是开餐厅。第 2 章讲的是餐厅整体怎么布局（开几家店、要不要中央厨房），这一章我们走进**一个厨房的内部**，看看灶台、刀具、人手怎么安排。

**乱糟糟的厨房**是这样的：

- 只有一个大师傅，切菜、炒菜、做甜点、洗碗、收银、记账全是他。
- 葱姜蒜放在收银台抽屉里，因为「上次顺手放那儿了」。
- 隔壁的面点师傅缺高汤，直接拿勺子去大师傅锅里舀，大师傅换了汤底配方，面点全变味了。
- 想换一种新的炒锅？对不起，灶台、排烟、锅架是焊死在一起的，要换只能把整个灶拆了。

**分好工位的厨房**是这样的：

- 切配台只管切配，炒锅只管炒，面点台只管面点。每个工位上的工具、原料都是为这件事准备的。
- 工位之间不直接伸手，而是通过**传菜口和出菜单**交流：切配台把切好的料放在传菜口，炒锅那边拿走就行，不关心是谁切的、用的哪把刀。
- 炒锅坏了换一口新的，只要尺寸能放上灶台，其他工位完全不受影响。

这两个厨房的区别，就是软件里说的两件事：

| 厨房 | 软件里叫 | 大白话 |
| --- | --- | --- |
| 一个工位上的东西，是不是都在为**同一件事**服务 | **内聚**（Cohesion） | 一个类、一个模块里的代码，是不是在干同一件事 |
| 工位和工位之间，**互相依赖**得有多紧 | **耦合**（Coupling） | 一个类改了，会不会逼着别的类也跟着改 |
| 传菜口、出菜单 | **接口**（Interface） | 双方约定好的「交接方式」，只认格式不认人 |

**高内聚**：每个工位只干一类事，干得很专一。
**低耦合**：工位之间只通过传菜口交接，换人换锅互不影响。

记住这张表，本节剩下的内容都是在把它展开。

---

## 3.1.2 内聚：一个类里的东西，是不是在干同一件事

### 一个简单的判断方法

拿一个类，试着用**一句不带「和」字的话**说出它是干什么的。

- `PriceCalculator`：「算订单应付多少钱。」一句话说完，内聚好。
- `OrderService`：「下单**和**算价**和**扣库存**和**发短信**和**导出日报**和**重置密码。」说不完，内聚差。

再换个角度：**这个类会因为几种不同的原因被修改？**

- 折扣规则变了，要改它；
- 短信服务商换了，要改它；
- 报表多加一列，要改它；
- 密码规则变了，也要改它。

一个类被四拨不同的人、因为四种不相干的原因改来改去，它的内聚一定很差。下一节的 SOLID 里，第一条「单一职责原则」就是把这句话变成了规则。

### 内聚的几个等级（了解即可）

教科书把内聚从差到好分成七级。你不用背，但看一眼能帮你识别「这个类为什么让我难受」：

| 等级 | 名字 | 意思 | 电商里的例子 |
| --- | --- | --- | --- |
| 最差 | 偶然内聚 | 放在一起纯属巧合 | `CommonUtils` 里有发短信、算 MD5、格式化日期、计算运费 |
| 差 | 逻辑内聚 | 「看起来是一类」，但每次只用其中一个分支 | `NotifyService.send(type)`，里面一个巨大的 if-else 区分短信、邮件、微信 |
| 差 | 时间内聚 | 因为「在同一时刻执行」被放在一起 | `onStartup()` 里加载商品缓存、初始化支付证书、清理临时文件 |
| 一般 | 过程内聚 | 因为「按顺序执行」被放在一起 | 一个 `placeOrder()` 方法从校验写到发短信，200 行 |
| 较好 | 通信内聚 | 操作的是同一份数据 | `OrderRepository` 的增删改查都围绕订单表 |
| 好 | 顺序内聚 | 上一步的输出是下一步的输入 | 读取购物车 → 计算价格 → 生成订单快照 |
| 最好 | 功能内聚 | 所有东西都为一个明确的功能服务 | `PriceCalculator` 只算钱 |

一句话：**往下走（功能内聚）是我们要的，往上走（偶然内聚）是我们要拆的。** 尤其是名字里带 `Utils`、`Helper`、`Manager`、`Common` 的类，十个里有八个是偶然内聚，要多看两眼。

---

## 3.1.3 耦合：改了 A，B 要不要跟着改

### 耦合是一定存在的

先澄清一个误解：**耦合不是坏东西，没有耦合的代码什么也干不了。** 下单服务一定要用到库存，一定要用到通知，这种依赖是业务决定的，躲不掉。

我们要管的是**耦合的方式**：是「伸手到别人锅里舀汤」，还是「通过传菜口按单子交接」。

### 耦合的几种方式，从紧到松

| 紧密程度 | 名字 | 意思 | 电商里的例子 | 为什么危险 |
| --- | --- | --- | --- | --- |
| 最紧 | 内容耦合 | 直接改别人的内部数据 | 订单模块直接 `UPDATE t_inventory`，绕过库存模块 | 库存模块加了「锁定库存」逻辑，订单模块完全不知道 |
| 很紧 | 公共耦合 | 大家共用一个全局变量、一张表 | 五个类都读写同一个静态 `Map<String,Integer> STOCK` | 谁改坏的？查不出来 |
| 紧 | 控制耦合 | 传一个「开关参数」去控制对方内部走哪个分支 | `placeOrder(..., notifyType="sms")` | 调用方必须知道对方内部有几种分支 |
| 一般 | 标记耦合 | 传了一个大对象，对方只用其中两个字段 | 算运费时传整个 `User` 对象，其实只用了城市 | 对方被迫依赖它不需要的东西 |
| 松 | 数据耦合 | 只传需要的简单数据 | `shippingFee(city, weight)` | 好 |
| 最松 | 消息耦合 | 通过接口或事件交流，不知道对方是谁 | 下单后发出「订单已创建」事件，谁关心谁去订阅 | 好，但要付出「流程不直观」的代价（3.3 节观察者模式会讲） |

前三种是我们要消灭的，后三种是可以接受的。

### 还有一种最常见的耦合：直接 new 具体的类

```java
// 在下单方法里面
new SmsGateway().send(phone, text);
```

这一行代码看起来人畜无害，问题在于：

- 下单服务**知道**了「通知是用短信发的」，还**知道**了用哪家短信网关。
- 想换成微信通知，要改下单服务。
- 想测下单流程，一跑就真的发短信、真的扣钱。

解决办法是让下单服务只依赖一个**接口**（`Notifier`），具体用哪个实现由外部传进来（这叫**依赖注入**，Spring 框架的核心功能就是干这个）。这正是「传菜口」的思想：我只管把菜放到传菜口，谁来端、怎么端，我不关心。

---

## 3.1.4 为什么「高内聚、低耦合」就是好代码

很多人把这六个字当口号背。我们换个问法：**它到底让你省了什么？**

| 你要做的事 | 低内聚、高耦合的代码 | 高内聚、低耦合的代码 |
| --- | --- | --- |
| 改一个折扣规则 | 在 300 行的 `placeOrder` 里找到那几行，改完心惊胆战，怕碰坏扣库存 | 打开 `PriceCalculator`，30 行，改完跑一下它的单元测试 |
| 把短信通知换成微信 | 改 `OrderService` 内部的 if-else，所有调用方都要改传的字符串 | 新增一个 `WeChatNotifier` 类，配置里换一下，原来的代码一行不改 |
| 写单元测试 | 测不了，一跑就连数据库、发短信 | 每个类都能单独测，用假对象代替外部依赖，毫秒级跑完 |
| 新同事上手 | 要先读懂一个 2000 行的类 | 看类名就知道每个类干什么，只读和自己任务相关的那个 |
| 两个人同时改 | 都在改 `OrderService`，天天代码冲突 | 一个改 `PriceCalculator`，一个改 `Notifier`，互不干扰 |
| 复用某个功能 | 只能复制粘贴，以后两份代码改不一致 | 直接调用那个类 |

总结成两句话：

- **高内聚**让「一个变化」只落在「一个地方」。
- **低耦合**让「一个地方的变化」不会传染到「别的地方」。

反过来，代码坏了的时候，你会闻到这几种「坏味道」（这是《重构》一书里的说法）：

- **霰弹式修改**：改一个需求，要在十几个文件里各改一点。说明一件事被拆散到了很多地方（内聚差）。
- **发散式变化**：一个类因为各种不相干的原因被反复修改。说明一个类里塞了好几件事（内聚差）。
- **牵一发动全身**：改 A 之后 B、C、D 都出了 bug。说明 A 和它们绑得太紧（耦合高）。
- **上帝类**：一个类几千行，所有人都要改它，没人敢重构它。

---

## 3.1.5 完整例子：把一个「上帝类」拆成职责清晰的几个类

下面走一遍完整的过程。代码在 [code/03-module/cohesion-coupling](../../code/03-module/cohesion-coupling/)，Java 和 Python 各一份，功能完全一样。

### 第 0 步：需求

一个小电商的下单功能：

1. 用户提交购物车（商品、数量）、会员等级、优惠券。
2. 检查库存够不够。
3. 算应付金额：金卡会员 9 折、银卡 95 折；有「满 100 减 20」的券且打折后满 100 元，再减 20 元。
4. 扣库存，保存订单。
5. 给用户发短信通知。

金额一律用**分**（整数）存，不用元（小数），避免 `0.1 + 0.2 = 0.30000000000000004` 这种误差。这是电商系统的常识，3.5 节的 `Money` 值对象会进一步讲。

### 第 1 步：先看「一把梭」写出来的版本

很多人第一次写会是这样（节选，完整代码见 `BadVersion.java` / `bad_version.py`）：

```java
static class OrderService {
    // 「数据库表」直接当成字段用（公共数据耦合：谁都能改）
    final Map<String, Integer> stockTable = ...;
    final Map<String, Long> priceTable = ...;
    final Map<String, String> userPassword = ...;
    final List<String> orderTable = ...;

    public String placeOrder(String userId, String level, Map<String, Integer> items,
                             String coupon, String notifyType) {
        // 1. 校验   2. 查库存（直接读表）
        // 3. 算价格
        long total = 0;
        for (var e : items.entrySet()) total += priceTable.get(e.getKey()) * e.getValue();
        if ("GOLD".equals(level)) total = total * 90 / 100;
        else if ("SILVER".equals(level)) total = total * 95 / 100;
        if ("MINUS20".equals(coupon) && total >= 10000) total -= 2000;
        // 4. 扣库存（直接改表）   5. 手工拼 SQL 存订单
        // 6. 发通知：直接 new 具体的类
        if ("sms".equals(notifyType)) {
            new SmsGateway().send(userPhone.get(userId), "订单已创建……");
        } else if ("email".equals(notifyType)) {
            new SmtpMailer().mail(...);
        }
        // 7. 打日志
        return orderId + ":" + total;
    }

    public String exportDailyReport() { ... }                 // 和下单无关
    public void resetPassword(String userId, String pwd) { ... } // 和下单更无关
}
```

运行 `java BadVersion.java`，会看到四个场景：

```
场景 1：我只想测一下「金卡会员 9 折 + 满 100 减 20」算得对不对
  可价格计算藏在 placeOrder 中间，没法单独调用，只能真的下一单：
    📱 [真实短信网关] 向 138****0001 发送：订单 O1 已创建，金额 28.8 元（扣费 0.05 元）
  结果：O1:2880（3200 分 × 0.9 = 2880 分，不满 100 元，券不生效）
  副作用：库存被扣了（苹果剩 6），还真的发了 1 条短信，花了钱！
```

只想验证一个算式，却扣了库存、发了短信。这就是「内聚差 + 耦合高」最直接的痛。

### 第 2 步：给每一行代码问一句「你因为什么会被修改」

拆分之前不要急着建类。先把这个方法里的代码按**变化的原因**分组：

| 代码 | 什么时候会改它 | 谁会来改 |
| --- | --- | --- |
| 折扣、优惠券规则 | 运营搞新活动 | 做营销的同事 |
| 查库存、扣库存 | 库存逻辑变了（比如加了「锁定库存」） | 做库存的同事 |
| 拼 SQL 存订单 | 换数据库、改表结构 | 做数据的同事 |
| 发短信、发邮件 | 换短信服务商、加微信通知 | 做消息的同事 |
| 校验 → 查库存 → 算价 → 扣库存 → 保存 → 通知 这个**顺序** | 下单流程变了 | 做下单的同事 |
| 导出日报 | 报表需求变了 | 做报表的同事 |
| 重置密码 | 账号安全规则变了 | 做账号的同事 |

一张表下来，拆分方案已经出来了：**一行就是一个职责，就是一个候选的类。** 日报和密码根本不属于下单，直接搬走。

### 第 3 步：先把「纯计算」抽出来

算钱这件事有个特点：**给定输入，输出永远一样，不碰数据库、不发消息。** 这种代码叫「纯函数」，是最容易抽、也最值得抽的。

```java
/** 只做一件事：给定商品、会员等级、优惠券，算出应付金额。没有任何外部依赖。 */
static class PriceCalculator {
    long total(List<OrderItem> items, MemberLevel level, String coupon) {
        long sum = items.stream().mapToLong(OrderItem::subtotal).sum();
        long afterDiscount = sum * level.percent / 100;
        if ("MINUS20".equals(coupon) && afterDiscount >= 10000) {
            afterDiscount -= 2000;
        }
        return afterDiscount;
    }
}
```

顺手做了两个小改进：

- 会员等级从字符串 `"GOLD"` 变成了枚举 `MemberLevel.GOLD(90)`，折扣比例跟着等级走，拼错字母编译器会报错。
- 购物车的一行从 `Map<String,Integer>` 变成了 `OrderItem(sku, quantity, unitPriceCents)`，「小计」这个计算放到了 `OrderItem` 自己身上。**数据和操作这份数据的代码放在一起，本身就是高内聚。**

现在想测价格，三行搞定，不需要数据库：

```java
PriceCalculator calc = new PriceCalculator();
check(calc.total(cart(), MemberLevel.GOLD, null) == 2880, "金卡 9 折：3200 分 → 2880 分");
check(calc.total(big, MemberLevel.SILVER, "MINUS20") == 9400, "银卡 95 折后 11400 分，再减 2000 分 = 9400 分");
```

### 第 4 步：把「外部的东西」藏到接口后面

库存、订单存储、通知，这三样有个共同点：**它们都和外部世界打交道**（数据库、短信网关），而且**具体用哪个实现可能会变**。我们为每一样定义一个接口，只写「要能做什么」，不写「怎么做」：

```java
interface Inventory {
    boolean has(String sku, int quantity);
    void deduct(String sku, int quantity);
}

interface OrderRepository {
    String nextId();
    void save(Order order);
}

interface Notifier {
    void orderPlaced(Order order);
}
```

Python 没有 `interface` 关键字，用 `typing.Protocol` 起同样的作用：

```python
class Notifier(Protocol):
    def order_placed(self, order: Order) -> None: ...
```

注意 `Notifier` 的方法名叫 `orderPlaced`（订单已创建），而不是 `sendSms`。**接口的名字要说「发生了什么业务上的事」，不要说「用什么技术去做」**，这样换技术时接口不用改。

### 第 5 步：剩下的「流程」只负责编排

```java
static class PlaceOrderService {
    private final Inventory inventory;
    private final PriceCalculator calculator;
    private final OrderRepository repository;
    private final Notifier notifier;

    // 依赖从外面传进来（依赖注入），而不是在里面 new
    PlaceOrderService(Inventory inventory, PriceCalculator calculator,
                      OrderRepository repository, Notifier notifier) { ... }

    Order place(String userId, MemberLevel level, List<OrderItem> items, String coupon) {
        if (items.isEmpty()) throw new IllegalArgumentException("购物车是空的");
        for (OrderItem item : items) {
            if (!inventory.has(item.sku(), item.quantity()))
                throw new IllegalStateException(item.sku() + " 库存不足");
        }
        long total = calculator.total(items, level, coupon);
        items.forEach(i -> inventory.deduct(i.sku(), i.quantity()));
        Order order = new Order(repository.nextId(), userId, List.copyOf(items), total);
        repository.save(order);
        notifier.orderPlaced(order);
        return order;
    }
}
```

读这段代码，你一眼就能看出下单的六个步骤，**每一步具体怎么做都在别的类里**。它像一个厨房的「领班」：不亲自切菜炒菜，只负责「先切、再炒、再装盘、再出菜」。

### 第 6 步：看看换来了什么

运行 `java GoodVersion.java`：

```
场景 3：产品经理说「改成微信通知」：只换一个参数，PlaceOrderService 零改动
    💬 [微信模板消息] 您的订单 O2 已创建
  ✅ 第二笔订单已保存

场景 4：测试下单流程：用假的通知器，不花一分钱
  ✅ 库存不足时报错，并且没有发出任何通知
```

加微信通知，只新增了一个类：

```java
static class WeChatNotifier implements Notifier {
    public void orderPlaced(Order order) {
        System.out.println("    💬 [微信模板消息] 您的订单 " + order.id() + " 已创建");
    }
}
```

测试下单流程，用一个什么都不发、只记账的假通知器：

```python
def test_out_of_stock_changes_nothing():
    service, inventory, repo, notifier = make_service({"A": 1})
    with pytest.raises(RuntimeError, match="库存不足"):
        service.place("u1", MemberLevel.NORMAL, [OrderItem("A", 3, 500)], None)
    assert inventory.stock["A"] == 1 and repo.saved == [] and notifier.received == []
```

### 第 7 步：用数字说话

代码目录里有一个 `measure.py`，它用 Python 自带的 `ast` 模块解析源码，给每个类算两个指标：

- **LCOM4**（Lack of Cohesion of Methods，方法间缺乏内聚的程度）：把「用到同一个属性、或者互相调用」的方法连起来，数一数能连成几堆。**1 堆 = 所有方法围绕同一批数据干活；2 堆以上 = 这个类里其实藏着几个不相干的类。**
- **直接创建的类**：方法里直接 `new` 了哪些「干活的类」。越多，说明和具体实现绑得越死。

```
=== bad_version.py ===
OrderService                 51    3      2   new: SmsGateway、SmtpMailer  |  注入: -  ⚠️ 内聚差

=== good_version.py ===
PriceCalculator               8    1      1   new: -  |  注入: -
PlaceOrderService            22    1      1   new: -  |  注入: inventory、calculator、repository、notifier
```

坏版本的 `OrderService` LCOM4 = 2：`resetPassword` 只用 `userPassword`，和其他方法没有任何交集，它根本不该在这个类里。好版本每个类都是 1，而且 `PlaceOrderService` 一个具体类都没有 new。

> 指标是体温计，不是医生。LCOM4 = 1 不代表设计一定好，但 LCOM4 = 5 的类几乎一定有问题。用它来**发现可疑的地方**，再用人的判断去确认。

### 前后对比

| | 上帝类版本 | 拆分后版本 |
| --- | --- | --- |
| 类的个数 | 1 个 `OrderService`（外加两个通知类） | 5 个职责类 + 几个可替换的实现 |
| 最长的方法 | 约 60 行 | 约 15 行 |
| 测价格要什么 | 真的下一单（扣库存、发短信） | `new PriceCalculator().total(...)` |
| 加微信通知改几处 | `placeOrder` 内部 + 所有调用方 | 新增 1 个类，原有代码 0 改动 |
| 代码总行数 | 少 | 多了大约 40% |

最后一行是诚实的代价：**拆分之后代码变多了，类变多了。** 这就引出了下一个问题：拆到什么程度算够？

---

## 3.1.6 优点和代价：拆分不是免费的

| 维度 | 不拆（一个大类） | 合理拆分 | 拆过头（每个方法一个类） |
| --- | --- | --- | --- |
| 读懂一个功能 | 要读完整个大类 | 看类名就知道去哪找 | 要在十几个文件之间跳来跳去 |
| 改一个规则 | 怕碰坏别的 | 只动一个类 | 一个规则被拆在 5 个类里，要改 5 处（又变成了霰弹式修改） |
| 单元测试 | 几乎没法写 | 好写 | 好写，但大部分测试只在测「转发调用」 |
| 代码量 | 最少 | 多 30% 到 50% | 翻倍，大量样板代码 |
| 新人上手 | 慢 | 快 | 慢（「这个 `OrderPriceCalculationStrategyFactoryProvider` 是干嘛的？」） |
| 适合 | 一次性脚本、原型、真的很小的功能 | 绝大多数业务代码 | 几乎没有 |

注意第三列：**拆过头会让内聚重新变差。** 本来是一件事（算价格），被拆成了 `BasePriceCalculator`、`MemberDiscountApplier`、`CouponApplier`、`PriceRounder`、`PriceCalculationPipeline` 五个类，每个类十行。想搞懂「价格到底怎么算」，要打开五个文件拼起来看。这件事本身的内聚被打碎了。

所以「高内聚」的准确意思是：**一件事放在一个地方，不多也不少。** 它既反对「很多事塞在一个地方」，也反对「一件事拆成很多地方」。

### 判断「该不该再拆」的三个问题

1. **这两部分会不会各自独立地变化？** 会员折扣和优惠券，是不是经常一个改了另一个不动？如果是，可以拆；如果每次都一起改，别拆。
2. **拆出来的部分有没有人要单独用？** 「价格试算」页面要单独用算价逻辑，所以 `PriceCalculator` 值得拆出来。
3. **拆出来以后，名字能不能起得清楚？** 如果你只能起出 `OrderHelper2` 这种名字，说明它不是一个独立的职责。

---

## 3.1.7 什么时候该动手拆，什么时候先别动

### 该拆的信号

- [ ] 一个类超过 500 行，或者一个方法超过 80 行（数字只是经验值，不是硬规定）。
- [ ] 你说不出这个类「是干什么的」，或者要用三个「和」字才能说完。
- [ ] 最近一个月，这个文件被**三个以上不同的需求**改过。
- [ ] 想写单元测试，却发现必须启动数据库、连网络才能测。
- [ ] 改了这里，别的模块出了 bug（耦合的连锁反应）。
- [ ] 一个类里有一堆 `if (type == ...)` 分支，而且分支还在增加（这是 3.3 节设计模式要解决的）。
- [ ] 多人同时改一个文件，代码冲突成为日常。

### 先别拆的情况

- 代码很短，一眼能看完，而且最近半年没怎么改过。**不变的代码，乱一点也不疼。**
- 这是一个原型或一次性脚本，下个月就要扔掉。
- 你还不清楚它以后往哪个方向变。**过早拆分，经常拆错方向**，等第二、第三个需求来了，看清楚变化在哪，再拆不迟。
- 团队对这块业务还很陌生。先让它跑起来、跑对了，再整理。

### 一棵小决策树

```mermaid
flowchart TD
    A[看到一个让你难受的类] --> B{最近半年经常被修改吗?}
    B -- 否 --> Z[先别动<br/>不变的代码乱一点也不疼]
    B -- 是 --> C{能用一句不带「和」的话<br/>说出它干什么吗?}
    C -- 能 --> D{方法里有没有直接 new<br/>数据库、短信、HTTP 客户端?}
    C -- 不能 --> E[按「变化的原因」分组<br/>拆成几个职责类]
    D -- 有 --> F[把外部依赖抽成接口<br/>从构造方法注入]
    D -- 没有 --> G{里面有不断增加的<br/>if type == 分支吗?}
    G -- 有 --> H[考虑设计模式<br/>见 3.3、3.4 节]
    G -- 没有 --> I[已经挺好了<br/>别为了拆而拆]
    E --> F
```

---

## 3.1.8 工具：别全凭感觉，让工具帮你量

| 用途 | Java 生态 | Python 生态 |
| --- | --- | --- |
| 代码质量总体检（类太大、方法太长、复杂度高、重复代码） | **SonarQube**（团队级，接 CI）、**SonarLint**（IDE 插件）、**PMD** | **pylint**（`too-many-instance-attributes` 等检查）、**ruff**、**radon**（圈复杂度、可维护性指数） |
| 看清依赖关系 | IntelliJ IDEA 的 **Dependency Matrix** / **Dependency Analyzer**、**jdeps**（JDK 自带） | **pydeps**（画模块依赖图）、**import-linter** |
| 把「不许依赖」写成自动检查 | **ArchUnit**：写一个单元测试，规定「订单包不许依赖用户包的内部类」，违反了 CI 就失败 | **import-linter**：在配置文件里声明分层和禁止的导入 |
| 帮你自动「注入依赖」 | **Spring** 的 IoC 容器（`@Service` + 构造器注入）、Guice、Dagger | **FastAPI** 的 `Depends`、`dependency-injector` 库，或者就手动在入口处组装 |

几个具体的用法建议：

- **从 IDE 插件开始**。SonarLint、pylint 装上就能用，打开文件就会标出「这个方法太长了」「这个类太复杂了」。
- **ArchUnit 是守住边界的利器**。规则写在测试里，比写在 wiki 上管用一百倍，因为它会让 CI 变红。3.6 节讲分层时会再提到它。
- **Spring 里坚持用构造器注入**，不要在字段上写 `@Autowired`。构造器参数一多，你会立刻感觉到「这个类依赖太多了，该拆了」，这本身就是一个耦合报警器。

### Spring 和 Python 生态里现成的「高内聚、低耦合」

你每天在用的框架，本身就是这两条原则的教科书：

- **Spring 的 IoC / 依赖注入**：你的 `OrderService` 只声明「我需要一个 `Notifier`」，Spring 负责找到并传进来。换实现只改配置或加一个 `@Primary`，这就是本节第 5 步的自动化版本。
- **Spring 的 `JdbcTemplate`、`RestTemplate`/`RestClient`**：把「连接、异常、资源释放」这些和业务无关的事集中在一个地方，你只写和业务有关的那几行。
- **Python 的模块和包**：一个 `.py` 文件就是一个天然的内聚单元，`__init__.py` 决定对外暴露什么。下划线开头的名字（`_helper`）表示「内部用的，别从外面调」，这是 Python 社区约定俗成的「降低耦合」手段。
- **FastAPI 的 `Depends`**：路由函数只声明需要一个数据库会话、一个当前用户，具体怎么创建由依赖函数负责，测试时可以用 `app.dependency_overrides` 换成假的。

---

## 3.1.9 常见误区

### 误区一：类越小越好

不是。前面讲了，一件事被拆成五个十行的类，内聚反而更差。**判断标准是「变化的原因」，不是「行数」。** 一个 300 行但只为一件事服务的类，比五个 60 行但互相纠缠的类好得多。

### 误区二：用了接口就是低耦合

```java
interface OrderServiceInterface { ... }       // 只有一个实现，永远不会有第二个
class OrderServiceImpl implements OrderServiceInterface { ... }
```

给每个类都配一个接口，而这个接口永远只有一个实现、也没人需要替换它，这只是多写了一个文件。**接口应该出现在「真的可能被替换」或者「需要在测试里替换」的地方**，比如数据库、外部服务、通知渠道。

更糟的是接口的方法签名里带着实现细节：

```java
interface Notifier { void sendSms(String phone, String text); }   // 名字叫 Notifier，其实只能发短信
```

这个接口和短信绑死了，换微信时接口本身也要改。

### 误区三：耦合越低越好，所以全部改成发事件

把每一次方法调用都改成「发一个事件，让对方去订阅」，耦合确实降到了最低，但代价是：**你再也没法顺着代码看懂流程了**。下单之后到底发生了什么？要全局搜索谁订阅了 `OrderCreated`。出了 bug，调用栈里看不到是谁触发的。

同步的、必须成功的步骤（比如扣库存）就用直接调用；可以晚一点、失败了也不影响主流程的步骤（比如发通知、加积分）才适合用事件。3.3 节讲观察者模式时会详细说。

### 误区四：一上来就设计得很完美

第一版代码有点乱是正常的。好的做法是：**写的时候守住两条底线**（不在业务方法里直接 new 外部服务；一个方法只做一层抽象的事），然后在**第二次、第三次修改同一块代码时**，顺手把它整理好。这叫「童子军规则」：离开营地时，让它比你来时更干净一点。

### 误区五：工具类是好东西，越多越方便

`CommonUtils`、`BizHelper` 是偶然内聚的重灾区。一个工具类慢慢会变成「不知道放哪的代码都扔这里」。每次想往工具类里加方法时，先问一句：**这个方法是不是应该属于某个业务对象？** 比如 `OrderUtils.calcTotal(order)` 应该是 `order.total()`。

---

## 3.1.10 检查清单

写完一个类、提交代码之前，花一分钟过一遍：

- [ ] 我能用一句不带「和」的话说出这个类是干什么的。
- [ ] 这个类只会因为**一种**原因被修改。
- [ ] 业务方法里没有直接 `new` 数据库连接、HTTP 客户端、短信客户端这类外部服务。
- [ ] 外部依赖都是通过构造方法传进来的，而且参数不超过 5 个左右。
- [ ] 没有「开关参数」（`type`、`mode`、`flag`）在控制对方内部走哪个分支。
- [ ] 没有直接读写别的模块的数据表或内部字段。
- [ ] 核心计算逻辑（价格、运费、积分）是纯的，可以不启动任何东西就单独测试。
- [ ] 没有为了「看起来专业」而创建只有一个实现、永远不会被替换的接口。
- [ ] 没有新增 `XxxUtils`、`XxxHelper`、`XxxManager` 这类说不清职责的类。

---

## 练习

1. **识别练习**：下面这个类有什么问题？属于哪种内聚？

   ```java
   class CommonService {
       String md5(String s) { ... }
       long calcShippingFee(String city, int weightGram) { ... }
       void sendWelcomeEmail(User u) { ... }
       List<Product> hotProducts() { ... }
   }
   ```

2. **耦合练习**：下面这个方法有哪几种耦合？怎么改？

   ```java
   long shippingFee(User user, boolean isExpress) {
       String city = user.getAddress().getCity();
       if (isExpress) { return city.equals("上海") ? 1500 : 2500; }
       return GlobalConfig.FREE_SHIPPING ? 0 : 800;
   }
   ```

3. **动手练习**：在本节代码的好版本里，增加一个需求：「下单成功后给用户加积分，每消费 1 元加 1 分」。你会把积分逻辑放在哪里？需要改 `PlaceOrderService` 吗？Java 和 Python 各写一份。

4. **度量练习**：用 `measure.py` 分析你自己项目里的一个 Python 文件（或者把一个 Java 大类手工翻译成伪代码分析），找出 LCOM4 最大的类，说说它里面藏着哪几个职责。

5. **思考题**：有同事说：「我们把 `PriceCalculator` 也抽成接口吧，万一以后有第二种算法呢？」你同意吗？什么情况下你会同意？

<details>
<summary>练习 1 参考答案</summary>

这是**偶然内聚**：四个方法除了「都放在 CommonService 里」之外没有任何关系。`md5` 是加密工具，运费是物流规则，欢迎邮件是用户通知，热门商品是商品查询。

改法：按职责搬家。`md5` 放到 `security` 包的 `Hashing` 工具（或者直接用 Spring 的 `DigestUtils` / Python 的 `hashlib`）；运费放到 `ShippingFeeCalculator`；欢迎邮件放到 `UserNotifier`；热门商品放到 `ProductQueryService`。

</details>

<details>
<summary>练习 2 参考答案</summary>

- **标记耦合**：传了整个 `User`，实际只用到城市。应该直接传 `city`。
- **控制耦合**：`isExpress` 这个布尔参数控制内部走哪个分支。可以拆成两个方法 `standardFee(city)`、`expressFee(city)`，或者在分支变多时用策略模式（3.4 节）。
- **公共耦合**：读了全局的 `GlobalConfig.FREE_SHIPPING`。应该通过构造方法把「是否包邮」的配置传进来，测试时才能控制它。

改完大概是：

```java
class ShippingFeeCalculator {
    private final boolean freeShipping;
    ShippingFeeCalculator(boolean freeShipping) { this.freeShipping = freeShipping; }
    long standardFee(String city) { return freeShipping ? 0 : 800; }
    long expressFee(String city) { return "上海".equals(city) ? 1500 : 2500; }
}
```

</details>

<details>
<summary>练习 3 参考思路</summary>

积分是一个独立的职责（积分规则会因为运营活动单独变化），应该放在一个新的类里，比如 `PointsService.reward(userId, totalCents)`。

接入方式有两种：

1. **直接调用**：给 `PlaceOrderService` 多注入一个 `PointsService`，在 `notifier.orderPlaced(order)` 后面调用它。简单直观，缺点是每加一件「下单后要做的事」，`PlaceOrderService` 就多一个依赖。
2. **观察者**：把 `Notifier` 泛化成「下单事件的监听者」列表，积分服务作为一个监听者注册进去，`PlaceOrderService` 完全不用改。这就是 3.3 节的观察者模式，在 Spring 里对应 `ApplicationEvent`。

只有积分一件事时，方案 1 就够了；「下单后要做的事」超过三件、而且还在增加时，换成方案 2。

</details>

<details>
<summary>练习 5 参考思路</summary>

现在不同意。`PriceCalculator` 是纯计算，没有外部依赖，测试时也不需要替换它，抽接口只是多一个文件。

会同意的情况：

- 真的出现了第二种算法，比如「企业客户用协议价，个人客户用会员折扣」，需要根据客户类型切换。这时候抽接口并配合策略模式（3.3、3.4 节）。
- 价格计算要调用外部的价格服务（比如另一个团队的定价系统），测试时需要用假的替代。

原则是：**等第二个实现真的出现时再抽接口。** 在只有一个实现时，抽接口的成本是确定的，收益是假设的。

</details>

---

## 本节小结

1. **内聚**：一个类里的东西是不是在干同一件事。判断方法：能不能用一句不带「和」的话说清楚；会因为几种原因被修改。
2. **耦合**：改了 A，B 要不要跟着改。耦合躲不掉，要管的是**方式**：通过接口、只传需要的数据，别伸手进别人锅里。
3. 拆分的依据是**变化的原因**：一种变化原因对应一个类。
4. 最实用的两个动作：**把纯计算抽出来**；**把外部依赖藏到接口后面、从构造方法注入**。
5. 拆分有代价，拆过头会让内聚重新变差。**一件事放在一个地方，不多也不少。**
6. 用 SonarQube、pylint、ArchUnit、import-linter 这些工具把感觉变成数字和规则。

---

**上一节**：[第 3 章导读](./README.md) ｜ **下一节**：[3.2 SOLID 五原则](./02-solid.md)
