# 3.1 高内聚、低耦合：从「上帝类」到职责清晰的下单服务

对应正文：[第 3 章 3.1 什么是好代码：高内聚、低耦合](../../../chapters/03-module/01-cohesion-coupling.md)

同一个「下单」需求写两遍：

| 文件 | 内容 |
| --- | --- |
| `java/BadVersion.java`、`python/bad_version.py` | 反面教材：一个 `OrderService` 包办校验、查库存、算价、扣库存、拼 SQL、发短信、导出报表、重置密码 |
| `java/GoodVersion.java`、`python/good_version.py` | 正面教材：拆成 `PriceCalculator`、`Inventory`、`OrderRepository`、`Notifier`、`PlaceOrderService`，彼此只通过接口说话 |
| `python/test_good_version.py` | 用 pytest 测好版本：不需要数据库、不需要网络，几毫秒跑完 |
| `python/measure.py` | 一个用标准库 `ast` 写的小「体检」工具，给每个类量一量内聚度（LCOM4）和耦合（直接 new 了谁） |

不依赖任何中间件，也不需要 Maven。

## 怎么跑

**Java（JDK 17+，单文件直接运行）**

```bash
cd java
java BadVersion.java
java GoodVersion.java
```

> Windows 终端如果中文是乱码，先执行 `chcp 65001`，或者加参数 `java -Dstdout.encoding=UTF-8 GoodVersion.java`。

**Python（3.10+）**

```bash
cd python
python bad_version.py
python good_version.py
python measure.py bad_version.py good_version.py

pip install -r requirements.txt    # 只有测试需要 pytest
python -m pytest -q
```

## 预期输出

`BadVersion`：想测一下价格，结果真的扣了库存、发了短信。

```
场景 1：我只想测一下「金卡会员 9 折 + 满 100 减 20」算得对不对
  可价格计算藏在 placeOrder 中间，没法单独调用，只能真的下一单：
    📱 [真实短信网关] 向 138****0001 发送：订单 O1 已创建，金额 28.8 元（扣费 0.05 元）
  结果：O1:2880（3200 分 × 0.9 = 2880 分，不满 100 元，券不生效）
  副作用：库存被扣了（苹果剩 6），还真的发了 1 条短信，花了钱！
```

`GoodVersion`：算钱可以单独测；换通知方式只换一个参数；测试用假通知器。

```
场景 1：单独测「算钱」，不需要数据库、不会发短信
  ✅ 金卡 9 折：3200 分 → 2880 分
  ✅ 不满 100 元，满减券不生效
  ✅ 银卡 95 折后 11400 分，再减 2000 分 = 9400 分

场景 3：产品经理说「改成微信通知」：只换一个参数，PlaceOrderService 零改动
    💬 [微信模板消息] 您的订单 O2 已创建
  ✅ 第二笔订单已保存

场景 4：测试下单流程：用假的通知器，不花一分钱
  ✅ 库存不足时报错，并且没有发出任何通知
```

`measure.py`：坏版本的 `OrderService` 的 LCOM4 是 2（里面藏着两个不相干的类），还直接 new 了两个具体的通知类；
好版本每个类的 LCOM4 都是 1，`PlaceOrderService` 的依赖全部从构造方法注入。

```
=== bad_version.py ===
OrderService                 51    3      2   new: SmsGateway、SmtpMailer  |  注入: -  ⚠️ 内聚差

=== good_version.py ===
PriceCalculator               8    1      1   new: -  |  注入: -
PlaceOrderService            22    1      1   new: -  |  注入: inventory、calculator、repository、notifier
```

pytest：

```
.......                                                                  [100%]
7 passed in 0.01s
```

## 自己动手

1. 给 `bad_version.py` 的 `OrderService` 再加一个「修改收货地址」的方法，重新跑 `measure.py`，看 LCOM4 变成几。
2. 在好版本里加一个 `EmailNotifier`，并写一个 `CompositeNotifier`（同时发短信和微信）。`PlaceOrderService` 需要改吗？
3. 把 `PriceCalculator` 里的会员折扣和满减拆成两个类，你觉得值得吗？（提示：看它们会不会各自独立变化，正文 3.1.7 节讨论了「拆过头」。）
