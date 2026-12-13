# 3.4 什么时候用模式，什么时候 if-else 就够了

> 📺 配套视频：[videos/ch03-04-when-to-use-patterns.mp4](../../videos/ch03-04-when-to-use-patterns.mp4) ｜ 💻 代码：[code/03-module/when-patterns](../../code/03-module/when-patterns/)

上一节学了八个模式，你可能已经跃跃欲试，想在下一个需求里用上几个。这一节先给你泼点冷水，再教你一个靠谱的判断方法。

还是厨房的比喻。街角一家小面馆，只卖牛肉面和炸酱面两种。老板在墙上的小黑板写两行字，客人说一声，后厨直接下面。这时候你要是给他上一套「点菜系统」：菜品管理、做法配置、打印小票，老板会觉得你在添乱。

三年后，小面馆开成了连锁店，菜单上有三十道菜，有套餐、有会员价、有外卖专供。这时候还靠一块小黑板和老板的记性，就一定会出错。该上点菜系统了。

**模式也是一样：不是「好东西越早用越好」，而是「疼了再用，用在疼的地方」。** 这一节我们拿一个真实需求「算运费」，完整走一遍它的一生：

1. **v1**：只有 2 种配送方式。if-else 是最好的写法。
2. **v2**：一年后长到 8 种，加了会员和偏远地区规则。if-else 开始疼了。
3. **v3**：用特征测试兜底，一小步一小步重构成策略模式，行为一点都不变。

代码在 [code/03-module/when-patterns](../../code/03-module/when-patterns/)，Java 是一个小 Maven 项目，Python 是纯标准库加 pytest：

```bash
cd code/03-module/when-patterns/java && mvn -q test && mvn -q compile exec:java
cd code/03-module/when-patterns/python && python demo.py && python -m pytest -q
```

---

## 3.4.1 v1：两种分支时，if-else 就是最好的写法

业务刚起步，产品说：「我们先支持两种配送方式。普通快递满 99 包邮，不满就首重 8 元、续重每公斤 2 元；同城配送只送上海，满 199 包邮，不满一口价 12 元。」

```java
public long fee(ShippingOrder o) {
    if (o.kind().equals("STANDARD")) {
        // 普通快递：满 99 包邮，否则首重 1kg 8 元，续重每 kg 2 元
        if (o.subtotalCents() >= 9900) {
            return 0;
        }
        int kg = Math.max(1, (o.weightGram() + 999) / 1000);
        return 800 + (kg - 1) * 200L;
    } else if (o.kind().equals("SAME_CITY")) {
        // 同城配送：只送仓库所在的上海，满 199 包邮，否则一口价 12 元
        if (!o.city().equals("上海")) {
            throw new IllegalArgumentException("同城配送只支持上海");
        }
        return o.subtotalCents() >= 19900 ? 0 : 1200;
    }
    throw new IllegalArgumentException("不支持的配送方式：" + o.kind());
}
```

这段代码哪里不好吗？我认为**哪里都好**：

- **所有规则在一屏之内**。产品问「同城满多少包邮」，你看一眼就能回答。
- **读代码不用跳**。没有接口、没有实现类、没有注册表，新人十秒钟看懂。
- **改起来也快**。产品说包邮门槛改成 89，你改一个数字，测试跑一下就完事。

现在假设你刚学完策略模式，忍不住给它「升级」一下，会得到什么？

```
ShippingRule.java              接口，4 行
StandardRule.java              实现类，15 行
SameCityRule.java              实现类，12 行
ShippingFeeCalculator.java     注册表 + 查找，25 行
ShippingConfig.java            把两个规则注册进去，10 行
```

20 行代码变成了 5 个文件、60 多行。读代码的人要在 5 个文件之间跳来跳去，才能拼出「运费到底怎么算」。而换来的「好处」是：**将来**加配送方式时不用改 `if-else`。可将来会不会加、加几种、怎么加，现在谁也不知道。

这就是常说的 **YAGNI**（You Aren't Gonna Need It，你不会需要它的）：为想象中的变化提前付出的复杂度，大部分时候都白付了。更糟的是，你提前设计的扩展点，往往**猜错了方向**：你以为将来会加配送方式，结果真正来的需求是「按商品类目算运费」，你的策略接口反而碍事。

> **经验法则（三次法则）**：同一个地方，第一次写，直接写；第二次因为同类需求要改它，忍一忍，注意一下；第三次又来了，该重构了。

---

## 3.4.2 v2：长到八种之后，if-else 开始疼

一年过去，业务发展得很好。运费需求一个接一个地来：

- 加了**经济快递**（便宜但慢，满 59 包邮，不送偏远地区）；
- 加了**次日达**（贵，会员半价，不送偏远地区）；
- 加了**冷链**（生鲜用，超过 299 包邮）；
- 加了**大件物流**（20kg 起，偏远地区加 50 元）；
- 加了**海外直邮**（按每 500 克计费）；
- 加了**到店自提**（免运费）；
- 普通快递加了**会员全免**和**偏远地区加 15 元**。

每个需求来的时候，最省事的做法都是「在 if-else 里再加一个分支」。一年后，这个方法长成了这样（节选，完整版在 `ShippingFeeV2.java`）：

```java
public long fee(ShippingOrder o) {
    String k = o.kind();
    boolean remote = REMOTE.contains(o.city());
    if (k.equals("STANDARD")) {
        if (o.member()) {
            return 0;                                   // 会员普通快递全免
        }
        int kg = Math.max(1, (o.weightGram() + 999) / 1000);
        long fee = 800 + (kg - 1) * 200L;
        if (remote) {
            return fee + 1500;                          // 偏远地区加 15 元，且不参与满额包邮
        }
        if (o.subtotalCents() >= 9900) {
            return 0;
        }
        return fee;
    } else if (k.equals("SAME_CITY")) {
        ...
    } else if (k.equals("ECONOMY")) {
        if (REMOTE.contains(o.city())) {               // 又写了一遍偏远判断
            throw new IllegalArgumentException("经济快递不送偏远地区");
        }
        ...
        int kg = o.weightGram() / 1000 + (o.weightGram() % 1000 == 0 ? 0 : 1);   // 取整写法和上面不一样
        ...
    } else if (k.equals("NEXT_DAY")) {
        ...
    } else if (k.equals("COLD_CHAIN")) {
        ...
        if (o.subtotalCents() > 29900) {                // 注意：这里是 >，不是 >=
            return 0;
        }
        ...
    } else if (k.equals("BULKY")) {
        ...
    } else if (k.equals("OVERSEAS")) {
        ...
    } else if (k.equals("PICKUP")) {
        return 0;
    } else {
        throw new IllegalArgumentException("不支持的配送方式：" + k);
    }
}
```

你能具体说出它「疼」在哪里吗？这很重要，因为**能说出具体的疼，才能判断该不该动它**。逐条数一下：

| 症状 | v2 里的样子 | 为什么疼 |
| --- | --- | --- |
| 方法太长 | 一个方法 90 多行，8 个分支 | 改冷链要先读懂前面 4 个分支，确认它们不会拦住你的订单 |
| 改动频繁 | 一年里被改了 7 次 | 每次都动同一个方法，每次都要全量回归 |
| 重复代码 | 「按 kg 取整」写了 4 遍，有 2 种写法 | 哪天要改成「按 0.5kg 取整」，很可能漏改一处 |
| 规则不一致 | 冷链用 `>`，其他都用 `>=` | 是故意的还是手误？没人记得，也不敢改 |
| 多人冲突 | 物流组和会员组都要改这个方法 | 合并代码时经常冲突 |
| 难以单独测试 | 测冷链要构造一个能走到第 5 个分支的订单 | 测试写得很累，于是越写越少 |

注意，**光是「分支多」本身不一定是问题**。如果 8 个分支各只有一行（比如只是查一个费率），一个 `switch` 照样很清楚。v2 的问题是：分支多，**并且**每个分支都有好几行逻辑，**并且**改动频繁，**并且**分支之间有大量重复。这几个信号叠在一起，才说明该重构了。

---

## 3.4.3 重构之前：先用「特征测试」把现在的行为锁住

决定重构以后，很多人的第一反应是直接开始改代码。千万别。**重构的定义是「不改变外部行为，只改内部结构」**。你怎么知道改完以后行为没变？靠测试。

可是 v2 这种「长歪了」的代码，往往没有什么像样的测试。这时候要先补一种特殊的测试，叫**特征测试**（Characterization Test）。

普通的单元测试问的是「**应该**是多少」，特征测试问的是「**现在**是多少」。做法很简单：

1. 挑一批有代表性的输入；
2. 用现在的代码（v2）跑一遍，**把输出原样记下来**，包括报错信息；
3. 把这张「输入 → 输出」表写成测试。

挑样例有诀窍：

- **每个分支至少一个**：8 种配送方式，外加「不认识的配送方式」。
- **每个边界两边各一个**：刚好 99 元和差 1 分；刚好 1000 克和 1001 克；刚好 20kg 和差 1 克。
- **每条特殊规则都覆盖到**：会员、偏远地区，以及它们的组合（「会员在偏远地区」）。
- **报错也是行为**：同城配送送北京要报错，错误信息也要一模一样。

本节代码里的样例表有 27 行，这是其中一部分：

```java
ok("普通 1kg 不满额", ShippingOrder.of("STANDARD", 1000, "杭州", 5000), 800),
ok("普通 1001 克算 2kg", ShippingOrder.of("STANDARD", 1001, "杭州", 5000), 1000),
ok("普通 刚好满 99 包邮", ShippingOrder.of("STANDARD", 3000, "杭州", 9900), 0),
ok("普通 差 1 分不包邮", ShippingOrder.of("STANDARD", 3000, "杭州", 9899), 1200),
ok("普通 会员全免（偏远也免）", ShippingOrder.of("STANDARD", 2000, "拉萨", 100).asMember(), 0),
err("同城 外地", ShippingOrder.of("SAME_CITY", 500, "北京", 10000), "同城配送只支持上海"),
ok("冷链 刚好 299 仍收费（v2 用的是 >）", ShippingOrder.of("COLD_CHAIN", 2000, "南京", 29900), 3500),
```

注意最后一行。冷链「刚好 299 元」时仍然收运费，这看起来很像 bug。**特征测试照样把它锁住**。原因是：

- 你不知道它是不是 bug。也许当初产品就是这么定的（「超过 299 才包邮」）。
- 就算它是 bug，修 bug 也是**改变行为**，不属于重构。把两件事混在一起，一旦线上出问题，你分不清是重构引入的，还是修 bug 引入的。

正确的做法：重构时原样保留，在代码里写一行注释；重构完成后，找产品确认，**单独提一次修改**。

测试代码本身很短，同一张样例表，分别跑在 v2 和 v3 上：

```java
@TestFactory
Stream<DynamicTest> v2_重构前的行为被锁住() {
    return check("v2", new ShippingFeeV2()::fee);
}

@TestFactory
Stream<DynamicTest> v3_重构后行为完全一致() {
    return check("v3", ShippingFeeCalculator.defaults()::fee);
}
```

Python 版用 pytest 的参数化更简洁：

```python
@pytest.mark.parametrize("impl", [v2_if_else_grown, v3_strategy], ids=["v2", "v3"])
@pytest.mark.parametrize("name,order,expected", CASES, ids=[c[0] for c in CASES])
def test_same_behaviour(impl, name, order, expected):
    if isinstance(expected, str):
        with pytest.raises(ValueError) as e:
            impl.fee(order)
        assert str(e.value) == expected
    else:
        assert impl.fee(order) == expected
```

---

## 3.4.4 重构过程：一小步，跑一次测试

有了安全网，就可以动手了。关键是**步子要小**：每一步都小到「如果测试红了，你马上知道是哪一行改坏的」，红了就撤回上一步。每一步完成后，最好都提交一次。

### 第 1 步：提取重复的小函数

先不碰结构，只把重复的东西收拢起来：

```java
final class Weights {
    static final Set<String> REMOTE = Set.of("乌鲁木齐", "拉萨", "喀什");

    /** 按 kg 向上取整，最少 1kg */
    static int kg(int gram) {
        return Math.max(1, (gram + 999) / 1000);
    }

    /** 首重 + 续重 */
    static long firstAndExtra(int gram, long first, long extraPerKg) {
        return first + (kg(gram) - 1) * extraPerKg;
    }

    static void rejectRemote(String city, String message) {
        if (REMOTE.contains(city)) {
            throw new IllegalArgumentException(message);
        }
    }
}
```

然后把 v2 里四处重复的取整、偏远判断，一处一处换成调用。注意经济快递那种「另一种写法」的取整：`gram / 1000 + (gram % 1000 == 0 ? 0 : 1)` 再和 1 取较大值，和 `max(1, (gram + 999) / 1000)` 结果一样吗？别靠脑子判断，**换完跑测试**。样例表里专门有「经济 0 克按 1kg」和「经济 2.5kg」两个样例，就是为了这种时候。

跑测试，全绿，提交。

### 第 2 步：每个分支提取成一个方法

用 IDE 的「提取方法」（IntelliJ 里是 `Ctrl+Alt+M`，Mac 上是 `⌥⌘M`），把每个分支的内容提取成独立的方法：

```java
public long fee(ShippingOrder o) {
    return switch (o.kind()) {
        case "STANDARD" -> standardFee(o);
        case "SAME_CITY" -> sameCityFee(o);
        case "ECONOMY" -> economyFee(o);
        // ... 其余 5 个
        default -> throw new IllegalArgumentException("不支持的配送方式：" + o.kind());
    };
}
```

**这一步做完，其实已经好很多了。** 每个方法都很短，`fee()` 本身一眼看清所有配送方式。如果你的场景到这里就不疼了（比如分支数稳定、只有一个人维护），**完全可以停在这一步**。不是每次重构都要走到「模式」才算完成。

跑测试，全绿，提交。

### 第 3 步：引入接口，把每个方法搬进一个类

```java
public interface ShippingRule {
    String kind();                      // 配送方式的代码，例如 STANDARD
    long fee(ShippingOrder order);      // 计算运费（分）；不支持的情况抛异常
}

class ColdChainRule implements ShippingRule {
    public String kind() { return "COLD_CHAIN"; }

    public long fee(ShippingOrder o) {
        Weights.rejectRemote(o.city(), "冷链不支持偏远地区");
        // 重构时原样保留 v2 的「>」。它是不是 bug，要找产品确认后，单独提一次修改，不要混在重构里。
        if (o.subtotalCents() > 29900) {
            return 0;
        }
        return 2500 + Weights.kg(o.weightGram()) * 500L;
    }
}
```

一次只搬一个，搬一个跑一次测试。`switch` 里对应的分支改成调用新类。

### 第 4 步：用查表替换 switch

8 个都搬完以后，`switch` 里每一行都是「名字 → 规则」的映射，这时候可以把它换成一张表：

```java
public class ShippingFeeCalculator {
    private final Map<String, ShippingRule> rules = new LinkedHashMap<>();

    public ShippingFeeCalculator(List<ShippingRule> rules) {
        rules.forEach(this::register);
    }

    public ShippingFeeCalculator register(ShippingRule rule) {
        if (rules.putIfAbsent(rule.kind(), rule) != null) {
            throw new IllegalStateException("配送方式重复注册：" + rule.kind());   // 防止两条规则抢同一个名字
        }
        return this;
    }

    public long fee(ShippingOrder o) {
        ShippingRule rule = rules.get(o.kind());
        if (rule == null) {
            throw new IllegalArgumentException("不支持的配送方式：" + o.kind());
        }
        return rule.fee(o);
    }
}
```

注意 `register` 里的重复检查。改成查表后，有一个新的风险：两个规则类不小心返回了同一个 `kind()`，后注册的会悄悄覆盖先注册的。`if-else` 不会有这个问题，查表会有。**每次重构都会换掉一些风险，也可能引入新的风险**，要有意识地补上。

跑测试，全绿，提交。重构完成。

### 第 5 步（单独提交）：处理可疑的行为

找产品确认冷链的 `>`。如果确认是 bug，改成 `>=`，同时**修改**特征测试里那一行的期望值（这时候它从「特征测试」变成了「需求测试」）。这次提交的说明里写清楚：「修复冷链 299 元不包邮的问题，已与产品确认」。

### 在 Spring 里，第 4 步更简单

给每个规则类加上 `@Component`，计算器的构造函数收一个 `List<ShippingRule>`，Spring 会把所有实现自动注入：

```java
@Component
class ColdChainRule implements ShippingRule { ... }

@Service
public class ShippingFeeCalculator {
    public ShippingFeeCalculator(List<ShippingRule> rules) { ... }   // Spring 自动注入全部规则
}
```

以后加「夜间配送」，只需要新增一个带 `@Component` 的类，计算器一行都不用改。

### 在 Python 里，策略可以就是函数

Python 不需要为每个策略写一个类。规则没有状态、只有一个方法时，函数就是最轻的策略。用一个小小的装饰器把函数登记到表里：

```python
RULES: dict[str, Rule] = {}


def rule(kind: str) -> Callable[[Rule], Rule]:
    def register(fn: Rule) -> Rule:
        if kind in RULES:
            raise ValueError(f"配送方式重复注册：{kind}")
        RULES[kind] = fn
        return fn
    return register


@rule("COLD_CHAIN")
def cold_chain(o: ShippingOrder) -> int:
    reject_remote(o.city, "冷链不支持偏远地区")
    if o.subtotal_cents > 29900:
        return 0
    return 2500 + kg(o.weight_gram) * 500


def fee(o: ShippingOrder) -> int:
    r = RULES.get(o.kind)
    if r is None:
        raise ValueError(f"不支持的配送方式：{o.kind}")
    return r(o)
```

这个 `@rule("...")` 写法你一定见过：Flask 的 `@app.route("/path")`、pytest 的 fixture、Celery 的 `@app.task`，都是「用装饰器把函数登记到一张表里」。

### 重构前后对比

| | v2（长歪的 if-else） | v3（策略） |
| --- | --- | --- |
| 加一种配送方式 | 改 `fee()`，加一个分支，全量回归 | 新增一个类，不碰已有代码 |
| 改冷链规则 | 在 90 行里找到第 5 个分支 | 打开 `ColdChainRule`，20 行 |
| 单独测冷链 | 要确认前面分支没拦住订单 | 直接 `new ColdChainRule().fee(...)` |
| 「按 kg 取整」 | 4 处，2 种写法 | 1 处 |
| 文件数 | 1 | 11 |
| 看清「所有配送方式」 | 读完一个长方法 | 看注册表，或者看目录 |

最后两行是 v3 的代价：文件变多了，「全局视角」需要额外的地方来提供。没有哪种写法是完美的，只是在 8 种配送方式、频繁变化的前提下，v3 的代价更划算。

---

## 3.4.5 不一定要一步跳到策略：中间还有好几种选择

if-else 和策略模式之间，其实有一整条光谱。很多时候，中间某一档就是最合适的：

| 写法 | 长什么样 | 适合什么时候 |
| --- | --- | --- |
| if-else / switch | 分支直接写逻辑 | 分支少（2 到 3 个）、每支很短、很少变 |
| 分支调方法 | `switch` 每一支只调用一个私有方法 | 分支多一些，但都在一个类里，一个团队维护 |
| 配置表 | `Map<类型, 参数>`，比如每种配送方式的首重和续重 | 各分支**算法一样，只是参数不同** |
| 枚举带行为 | Java `enum` 每个值实现一个抽象方法；Python `Enum` 配函数 | 类型固定、数量有限，希望编译期就检查完整 |
| 策略 + 注册表 | 本节的 v3 | 分支多、每支逻辑多、经常新增、可能多人维护 |
| 规则引擎 / 配置化 | Drools、Aviator 表达式、后台配置界面 | 业务人员要**自己**改规则，不想每次都发版 |

几个特别值得一说的：

**配置表**。如果 8 种配送方式只是「首重多少、续重多少、满多少包邮」不同，计算公式完全一样，那根本不需要 8 个类，一张表就够了：

```java
record FeeParams(long first, long extraPerKg, long freeThreshold) {}

static final Map<String, FeeParams> PARAMS = Map.of(
        "STANDARD", new FeeParams(800, 200, 9900),
        "ECONOMY", new FeeParams(600, 150, 5900),
        "NEXT_DAY", new FeeParams(1800, 600, Long.MAX_VALUE));
```

这比策略模式简单得多，而且参数还可以挪到数据库或配置中心里。本节的例子之所以用策略，是因为冷链、大件、海外的**算法本身**就不一样。

**Java 17 的 switch 表达式和 sealed 接口**。如果配送方式是一组固定的类型，用 `sealed interface` 加 `switch` 模式匹配，编译器会检查你有没有漏掉某种类型。这是现代 Java 里 if-else 的「升级版」，很多时候比策略模式更合适。Python 3.10 的 `match` 语句也有类似的作用。

**规则引擎**。当产品说「我们希望运营同学自己在后台配置运费规则，不用每次找开发」，那问题就从「代码怎么组织」变成了「规则怎么配置」。这时候可以考虑规则引擎或者自研配置化方案。但要清楚代价：规则一旦配置化，**测试、审查、回滚**都要另外建设，配错了一条规则就可能全站运费出错。大部分团队在很长时间里都不需要走到这一步。

---

## 3.4.6 优点和代价：if-else 与策略

| | if-else | 策略模式 |
| --- | --- | --- |
| 代码量 | 少 | 多（接口 + 每种一个类 + 注册） |
| 读懂全貌 | 快，一屏看完 | 慢，要在多个文件之间跳 |
| 加一种新类型 | 改老代码，要回归所有分支 | 加新代码，不碰老分支 |
| 单独测试一种 | 难 | 容易 |
| 多人并行修改 | 容易冲突 | 各改各的文件 |
| 重复逻辑 | 容易在分支里复制粘贴 | 逼着你提取公共部分 |
| 新风险 | 分支顺序写错、漏写 `else` | 重复注册、忘记注册 |
| 适合 | 2 到 3 种、很少变 | 5 种以上、经常变、逻辑多 |

## 3.4.7 什么时候该重构：信号清单

**出现下面这些信号，说明该从 if-else 往模式走了**（出现得越多越该动）：

- 同一个 `if-else` 或 `switch`，**最近三个月被改了三次以上**（`git log -L` 或 `git log --follow 文件` 能查到）；
- 分支数超过 5 个，**并且**每个分支都有好几行逻辑；
- 分支之间有明显的**复制粘贴**，而且已经出现了不一致；
- **多个人或多个小组**要改同一个方法，经常冲突；
- 你想给其中一个分支写测试，却发现很难构造出只走到它的输入；
- 同样的分支判断（`if (kind == ...)`）出现在**好几个地方**：算运费时判断一次，算时效时又判断一次，显示文案时再判断一次。这是最强的信号，说明「配送方式」应该成为一个有行为的东西了。

**出现下面这些信号，先别动**：

- 分支只有两三个，一年没变过；
- 你说不出具体疼在哪，只是觉得「不够优雅」；
- 没有测试，也没时间补特征测试（没有安全网的重构，比不重构更危险）；
- 这段代码马上要被整个替换掉（比如下季度要换成第三方运费服务）；
- 你下周就要发版，这次改动不是为了这个需求。

### 决策树

```mermaid
flowchart TD
    A[一段按类型分支的代码] --> B{分支数和每支长度?}
    B -->|2~3 支，每支几行| C[保持 if-else]
    B -->|分支多或每支逻辑多| D{各分支算法一样<br/>只是参数不同?}
    D -->|是| E[配置表<br/>Map 类型 到 参数]
    D -->|否| F{最近经常改?<br/>多人改? 有重复?}
    F -->|都没有| G[分支调方法<br/>每支提成私有方法]
    F -->|有| H{有测试兜底吗?}
    H -->|没有| I[先补特征测试]
    I --> J
    H -->|有| J{类型固定、希望编译期检查?}
    J -->|是| K[枚举带行为<br/>或 sealed + switch]
    J -->|否，经常新增| L[策略 + 注册表]
    L --> M{业务要自己改规则?}
    M -->|是，且能建好测试和回滚| N[规则配置化 / 规则引擎]
    M -->|否| O[停在策略]
```

## 3.4.8 常见误区

1. **「if-else 是坏代码」**。不是。if-else 是最直接、最容易读懂的写法。坏的是「长歪了还不管」的 if-else，不是 if-else 本身。
2. **「提前设计好扩展点，将来省事」**。大部分提前设计的扩展点都猜错了方向，或者根本没用上。等第三次再抽象，你对变化的方向看得最清楚。
3. **「重构顺便把 bug 修了」**。重构和改行为要分开。混在一起，出了问题你分不清原因，也没法单独回滚。
4. **「重构就是推倒重写」**。重构是一系列很小的、每一步都保持行为不变的改动。推倒重写是另一件事，风险大得多。
5. **「没有测试也能小心地重构」**。没有测试的重构只是「改代码，然后祈祷」。先补特征测试，哪怕只有十几个样例。
6. **「重构一定要走到模式才算完」**。很多时候，把每个分支提取成一个方法就够了，停在那一步完全没问题。
7. **「换成策略就不会出错了」**。查表会引入新的风险：重复注册、忘记注册、名字拼错。要有意识地补检查。

## 3.4.9 检查清单

决定是否重构之前：

- [ ] 我能说出这段代码**具体**疼在哪里吗？（不是「不够优雅」）
- [ ] 最近的修改记录支持我的判断吗？（`git log` 看一下改动频率）
- [ ] 有测试吗？没有的话，我准备好先补特征测试了吗？
- [ ] 样例覆盖了每个分支、每个边界的两边、每条特殊规则和每种报错吗？

重构过程中：

- [ ] 每一步都足够小吗？每一步之后都跑测试了吗？
- [ ] 每一步都单独提交了吗？
- [ ] 发现可疑行为时，是原样保留并加注释，而不是顺手改掉吗？
- [ ] 新写法引入的新风险（重复注册、忘记注册）补上检查了吗？

重构之后：

- [ ] 可疑行为找产品确认了吗？修改是单独提交的吗？
- [ ] 新人能在哪里看到「一共支持哪些类型」？

## 3.4.10 练习题

**1.** 你们的商品详情页要显示「运费说明」文案，需要按配送方式显示不同的文字。现在代码里，`ShippingFeeCalculator` 按配送方式算运费，`ShippingTextService` 里又有一个 8 个分支的 `switch` 返回文案。你会怎么改？

<details>
<summary>参考答案</summary>

这是「同样的分支判断出现在好几个地方」的典型信号。最自然的做法是让「配送方式」这个东西自己知道自己的文案：在 `ShippingRule` 接口上加一个方法 `String description()`，每条规则各自实现，然后删掉 `ShippingTextService` 里的 `switch`。

这样以后新增一种配送方式，编译器会强制你同时提供运费算法和文案，不会出现「运费能算了，详情页却显示空白」的问题。

如果文案只是纯展示用、经常由运营修改，也可以放到配置里，按配送方式的代码查表，而不放进规则类。

</details>

**2.** 下面这段代码要不要重构成策略模式？

```python
def tax_rate(region: str) -> Decimal:
    if region == "CN":
        return Decimal("0.13")
    elif region == "HK":
        return Decimal("0")
    elif region == "JP":
        return Decimal("0.10")
    elif region == "US":
        return Decimal("0.07")
    raise ValueError(region)
```

<details>
<summary>参考答案</summary>

不要用策略。每个分支只是返回一个数字，算法完全一样，只是参数不同。这正是「配置表」的场景：

```python
TAX_RATES = {"CN": Decimal("0.13"), "HK": Decimal("0"), "JP": Decimal("0.10"), "US": Decimal("0.07")}

def tax_rate(region: str) -> Decimal:
    try:
        return TAX_RATES[region]
    except KeyError:
        raise ValueError(region) from None
```

甚至维持原样也完全可以接受，4 个分支一眼就看完了。只有当某个地区的计算方式变得不一样（比如美国要按州算），才值得为它单独写逻辑。

</details>

**3.** 同事重构了一个 600 行的 `if-else`，提交了一个 PR：删掉旧代码，新增 15 个策略类，同时「顺手修复了 3 个历史 bug」，没有新增测试，理由是「每个策略类都很简单，一看就对」。你会怎么评审？

<details>
<summary>参考答案</summary>

至少提三点：

1. **先补特征测试**：在旧代码上补一批特征测试，证明新旧两版对同样的输入给出同样的输出。没有测试，「一看就对」靠不住，尤其是 600 行代码里一定有很多边界情况。
2. **把重构和修 bug 分开**：「顺手修复的 3 个 bug」要拆到单独的 PR 里，每个都写清楚是什么问题、和谁确认过。否则上线后运费出问题，没法判断是重构引入的还是修 bug 引入的，也没法只回滚其中一部分。
3. **拆成小步**：一次性删 600 行、加 15 个类，评审几乎不可能看仔细。可以按「提取公共函数 → 每个分支提成方法 → 一个一个搬进策略类 → 替换为查表」拆成多个 PR，每个 PR 都跑同一套特征测试。

</details>

**4.** 特征测试的样例表里，如果你只写了 8 个样例（每种配送方式一个），会漏掉哪些重要情况？请至少说出 3 种。

<details>
<summary>参考答案</summary>

- **边界**：刚好满 99 元和差 1 分；刚好 1000 克和 1001 克；大件刚好 20kg 和差 1 克。取整和比较运算符写错，只有边界样例能发现。
- **特殊规则**：会员、偏远地区，以及它们的组合（会员在偏远地区用普通快递是免运费，而大件在偏远地区要加钱）。
- **报错**：同城送外地、经济快递送偏远地区、大件不足 20kg、不认识的配送方式。报错也是行为，错误信息变了，前端的提示可能就不对了。
- **可疑行为**：冷链刚好 299 元。不锁住它，重构时很可能被「顺手」改成 `>=`，悄悄改变了线上行为。

</details>

## 小结

- **模式是「疼了再用」的东西**。两三个分支、很少变化时，if-else 就是最好的写法，硬上模式只会增加阅读成本。
- **判断疼不疼要看具体信号**：改动频率、分支长度、重复代码、多人冲突、难以测试，以及同样的判断散落在多处。
- **重构之前先补特征测试**：问「现在是多少」，不问「应该是多少」，可疑的行为也照样锁住。
- **重构要小步走**：提取公共函数、每支提成方法、引入接口、替换为查表，每一步都跑测试、都提交。
- **重构和修 bug 分开**。
- **不一定要走到策略**：分支调方法、配置表、枚举带行为，都可能是最合适的终点。

下一节，我们从「一个类怎么写」上升到「一组业务对象怎么组织」：用 DDD 的战术设计，把订单、订单行、金额这些概念组织成一个能自己守住规则的「聚合」。

---

**上一节**：[3.3 八个高频设计模式](./03-design-patterns.md) ｜ **下一节**：[3.5 DDD 战术设计：用一个订单聚合讲透](./05-ddd-tactical.md)
