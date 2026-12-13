# 3.2 SOLID 五原则：每条一个「反例 → 正例」

对应正文：[第 3 章 3.2 SOLID 五原则](../../../chapters/03-module/02-solid.md)

五个原则，五个电商场景，每个文件里都是**先反例、后正例**，运行时会把反例的问题和正例的效果都打印出来。

| 原则 | 场景 | 反例的问题 | 正例的做法 | Java | Python |
| --- | --- | --- | --- | --- | --- |
| S 单一职责 | 开电子发票 | 算税、排版、存档挤在一个类，三拨人改同一个文件 | `TaxCalculator`、`InvoiceFormatter`、`InvoiceArchive` 各管一件事 | `SrpDemo.java` | `srp.py` |
| O 开闭 | 下单送积分 | 每加一个积分活动就改一次 `if` | 每个活动是一个 `PointsRule`，加活动 = 加一个类 | `OcpDemo.java` | `ocp.py` |
| L 里氏替换 | 售后退款 | 货到付款继承了「能退款」的父类，批量退款到一半崩溃 | 「能退款」单独成为 `Refundable` 接口 | `LspDemo.java` | `lsp.py` |
| I 接口隔离 | 接入多家物流 | 同城跑腿被迫实现报关、冷链，只能抛异常或返回假数据 | 拆成 `Shipping`、`ColdChainCapable`、`CustomsCapable` | `IspDemo.java` | `isp.py` |
| D 依赖倒置 | 跨境商品汇率换算 | 业务类直接 new 银行 SDK，测试必须联网 | 业务定义 `ExchangeRateProvider`，银行和固定汇率都去实现它 | `DipDemo.java` | `dip.py` |

不依赖任何中间件，不需要 Maven。

## 怎么跑

**Java（JDK 17+）**

```bash
cd java
java SrpDemo.java
java OcpDemo.java
java LspDemo.java
java IspDemo.java
java DipDemo.java
```

> Windows 终端中文乱码时，先执行 `chcp 65001`，或者加 `-Dstdout.encoding=UTF-8`。

**Python（3.10+）**

```bash
cd python
python srp.py      # 其余同理：ocp.py lsp.py isp.py dip.py

pip install -r requirements.txt
python -m pytest -q
```

## 预期输出（节选）

```
== LspDemo
反例：CashOnDeliveryPayment 是 Payment 的子类，却做不到 refund
  💥 批量退款崩溃：货到付款不支持线上退款（O1 已退，O2 卡住，数据不一致）

正例：「能退款」单独成为一个接口，只有做得到的才实现它
  ✅ refundOnline 只接收 Refundable，货到付款根本传不进来（编译期就拦住了）
    微信原路退回 100
    订单 O2 转人工：联系用户线下退款 200
  ✅ 售后流程不再崩溃，货到付款转线下处理

== OcpDemo
正例：活动 = 规则，加活动 = 加一个类
  ✅ 258 元 + 首单 100，生日翻倍 = 716 分
  ✅ 新增 FridayRule 后 = 766 分，PointsCalculator 没改一行

== DipDemo
反例：想测一下换算逻辑，却必须真的联网调用银行
    🌐 [联网] 请求银行汇率接口 USD/CNY（真实调用，可能超时）
正例：测试时注入固定汇率，不联网、结果可预期
  ✅ 19.99 美元 × 7.00 = 139.93 元
  ✅ 测试过程没有联网
```

pytest：

```
......                                                                   [100%]
6 passed in 0.03s
```

## Java 和 Python 的一点差别

- Java 的接口在**编译期**检查：把 `CashOnDelivery` 传给只收 `Refundable` 的方法，代码根本编译不过。
- Python 的 `Protocol` 只在 **mypy / pyright 这类类型检查器**里生效，运行时不拦。所以 Python 版在关键入口加了 `isinstance` 检查（配合 `@runtime_checkable`）。真实项目建议在 CI 里跑 `mypy --strict`。

## 自己动手

1. 在 `OcpDemo` 里加一个「大促三倍积分」规则。思考：它应该放在 `BirthdayRule` 前面还是后面？规则的**顺序**也是一种需要管理的东西，你会怎么让它可配置？
2. 在 `IspDemo` 里加一个「京东物流」，它有冷链但不能报关。需要改哪些已有代码？
3. 给 `DipDemo` 加一个「带缓存的汇率提供者」：它包住另一个 `ExchangeRateProvider`，1 分钟内只真正查一次。这其实就是 3.3 节的装饰器模式。
