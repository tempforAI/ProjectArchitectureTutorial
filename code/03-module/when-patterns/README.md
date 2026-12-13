# 3.4 什么时候用模式，什么时候 if-else 就够了：运费计算的一生

对应正文：[第 3 章 3.4 什么时候用模式](../../../chapters/03-module/04-when-to-use-patterns.md)

同一个需求「算运费」，看它从 2 种配送方式长到 8 种的全过程：

| 版本 | 配送方式 | 写法 | 结论 |
| --- | --- | --- | --- |
| v1 | 普通快递、同城配送（2 种） | 一个 `if-else`，20 行 | **最好的写法**，别加模式 |
| v2 | 再加经济、次日达、冷链、大件、海外、自提（8 种）+ 会员规则 + 偏远地区规则 | 一个 90 多行的 `if-else`，重复代码、写法不统一、可疑的 `>` | 疼了，该重构了 |
| v3 | 同样 8 种 | 策略：一种配送方式一条规则，计算器只查表 | 行为和 v2 **一模一样**，由特征测试保证 |

重构的安全网是**特征测试**（Characterization Test）：先把 v2 的真实输出原样记成一张样例表（27 个样例，覆盖每个分支、每个边界、会员和偏远规则，以及报错），然后 v2 和 v3 都必须通过同一张表。

## 目录

```
java/                                   Maven 项目（JDK 17+，只有 JUnit 一个测试依赖）
  src/main/java/com/example/shipping/
    ShippingOrder.java                  三个版本共用的输入
    v1/ShippingFeeV1.java               两种方式：if-else
    v2/ShippingFeeV2.java               八种方式：长歪了的 if-else
    v3/ShippingRule.java                策略接口
    v3/Weights.java                     从 v2 里提取出来的公共小函数
    v3/*Rule.java                       8 条规则，一种配送方式一个类
    v3/ShippingFeeCalculator.java       计算器：按名字查规则
    Cases.java                          特征测试样例表
    Demo.java                           演示入口
  src/test/java/.../CharacterizationTest.java   同一张样例表跑 v2 和 v3
python/                                 和 Java 完全对应（纯标准库 + pytest）
  model.py  v1_if_else.py  v2_if_else_grown.py  v3_strategy.py  cases.py  demo.py  test_characterization.py
```

## 怎么跑

**Java（JDK 17+，Maven 3.9+）**

```bash
cd java
mvn -q test                     # 56 个测试：v2 和 v3 各 27 个样例 + 2 个单独的测试
mvn -q compile exec:java        # 运行演示
```

> Windows 终端中文乱码时，先执行 `chcp 65001`。

**Python（3.10+）**

```bash
cd python
python demo.py
pip install -r requirements.txt
python -m pytest -q             # 56 个测试
```

## 预期输出（节选）

```
== v1：两种配送方式，if-else 最清楚
  普通快递 1.5kg 50 元 → 1000 分
  同城配送 上海 50 元   → 1200 分

== 特征测试：v2（一大坨 if-else）和 v3（策略）对每个样例的结果必须一模一样
  ✅ 普通 1kg 不满额 → 800
  ✅ 普通 1001 克算 2kg → 1000
  ✅ 普通 刚好满 99 包邮 → 0
  ...
  ✅ 冷链 刚好 299 仍收费（v2 用的是 >） → 3500
  ...
  ✅ 不认识的配送方式 → 报错：不支持的配送方式：DRONE
  一致 27 / 27

== 重构之后加新需求：「夜间配送」每单 20 元，只需新增一条规则
  夜间配送 → 2000 分
  现在支持：[STANDARD, SAME_CITY, ECONOMY, NEXT_DAY, COLD_CHAIN, BULKY, OVERSEAS, PICKUP, NIGHT]
```

## 自己动手重构一遍（推荐）

最好的学习方式是自己从 v2 重构到 v3。步骤如下，**每一步之后都跑一次测试**：

1. 复制 `ShippingFeeV2.java` 为你自己的版本，把测试里的实现换成你的。跑测试，确认全绿。
2. **提取函数**：把重复的「按 kg 向上取整」「偏远判断」提取成私有方法。跑测试。
3. **每个分支提取成一个方法**：`standardFee(o)`、`sameCityFee(o)`……`if-else` 里只剩一行调用。跑测试。
4. **引入接口**：定义 `ShippingRule`，把第 3 步的每个方法搬进一个实现类。跑测试。
5. **用查表替换 if-else**：`Map<String, ShippingRule>`，删掉整个 `if-else`。跑测试。
6. 最后单独提一次修改，找产品确认冷链的 `>` 是不是 bug。**这一步不属于重构**，要和重构分开提交。

IntelliJ IDEA 的 `Refactor → Extract Method`（Ctrl+Alt+M / ⌥⌘M）可以安全地完成第 2、3 步。
