# 3.3 八个常用设计模式：全部是电商场景

对应正文：[第 3 章 3.3 八个常用设计模式](../../../chapters/03-module/03-design-patterns.md)

每个模式一个小例子，Java 和 Python 功能完全对应。每个文件都能单独运行，运行时会打印过程，并用 `check`/`assert` 自己检查结果。

| 模式 | 电商场景 | 一句话 | Java | Python |
| --- | --- | --- | --- | --- |
| 策略 | 支付方式选择 | 同一件事有多种做法，运行时挑一种 | `StrategyDemo.java` | `strategy.py` |
| 工厂 | 创建不同渠道的支付客户端 | 把「怎么造出来」集中到一处 | `FactoryDemo.java` | `factory.py` |
| 模板方法 | 不同报表导出 | 流程骨架固定，子类只填空 | `TemplateMethodDemo.java` | `template_method.py` |
| 观察者 | 下单后通知 | 发生了一件事，关心的人自己来听 | `ObserverDemo.java` | `observer.py` |
| 责任链 | 下单校验链 | 一串检查排成链，任何一环都能拦下 | `ChainDemo.java` | `chain.py` |
| 状态机 | 订单状态流转 | 合法的状态变化写成一张表 | `StateMachineDemo.java` | `state_machine.py` |
| 装饰器 | 优惠计算叠加 | 一层层包装，每层在结果上再加工 | `DecoratorDemo.java` | `decorator.py` |
| 适配器 | 接入第三方物流 | 给别人的接口做个转接头 | `AdapterDemo.java` | `adapter.py` |

`decorator.py` 还额外演示了 **Python 的 `@装饰器` 语法**（`@timed`、`@functools.lru_cache`）和**设计模式里的装饰器**有什么区别。

不依赖任何中间件，不需要 Maven，也不需要联网。

## 怎么跑

**Java（JDK 17+，单文件直接运行）**

```bash
cd java
java StrategyDemo.java
java FactoryDemo.java
java TemplateMethodDemo.java
java ObserverDemo.java
java ChainDemo.java
java StateMachineDemo.java
java DecoratorDemo.java
java AdapterDemo.java
```

一次全跑（Linux / macOS）：

```bash
cd java && for f in *.java; do echo "== $f"; java "$f"; done
```

> Windows 终端中文乱码时，先执行 `chcp 65001`，或者加 `-Dstdout.encoding=UTF-8`。

**Python（3.10+）**

```bash
cd python
python run_all.py          # 依次运行 8 个演示
python strategy.py         # 也可以单独运行某一个

pip install -r requirements.txt
python -m pytest -q        # 8 个测试
```

## 预期输出（节选）

```
===== 观察者：下单后通知 =====
  🛒 订单 O1 已保存
    📱 短信：订单 O1 已创建
    🎁 积分 +258
    📦 通知仓库备货
  ✅ 一次下单，三个订阅者各自完成自己的事

  新需求：下单后更新推荐系统。只需要再订阅一个，OrderService 不用改：
  🛒 订单 O2 已保存
    📱 短信：订单 O2 已创建
    🎁 积分 +20000
    ⚠️ 订阅者「仓库备货」出错，已记录，稍后重试：仓库系统超时
  ✅ 仓库系统超时，但订单照样成功，积分和推荐也照样处理了

===== 责任链：下单校验 =====
  u1 买 SKU-1 × 2：经过 参数 → 黑名单 → 库存 → 限购 → 通过
  bad-guy 买 SKU-1 × 1：经过 参数 → 黑名单 → 拒绝：账号存在风险，暂不能下单
  u1 买 SKU-2 × 3：经过 参数 → 黑名单 → 库存 → 拒绝：库存不足
  u1 买 SKU-1 × 9：经过 参数 → 黑名单 → 库存 → 限购 → 拒绝：每人限购 5 件

===== 状态机：订单状态流转 =====
    待付款 --付款--> 已付款（扣减库存）
    已付款 --发货--> 已发货（生成物流单）
    已发货 --确认收货--> 已完成（发放积分）
  ✅ 被拒绝：订单状态为「已取消」时不能「发货」

===== 装饰器：优惠叠加 =====
  原价 32000 → 满300减40 → 会员95折 → 券10元        = 25600 分
  原价 32000 → 券10元 → 会员95折 → 满300减40        = 29450 分
  ✅ 换个顺序：320 → 310 → 294.5，不满 300，满减失效（顺序必须由业务规则定死）
```

## 读代码的顺序建议

1. 先看**策略**和**工厂**：它们最常见，而且经常一起出现（工厂负责造出策略，收银台负责用）。
2. 再看**观察者**和**责任链**：这是 Spring 里你每天都在用、却可能没意识到的两个模式（`@EventListener`、`Filter`）。
3. **状态机**是电商订单的必修课，注意它是「表驱动」写法，比教科书里每个状态一个类的写法更实用。
4. 最后看**装饰器**和**适配器**：两者都是「包一层」，区别是装饰器不改接口、只加功能；适配器改接口、不加功能。

## 动手改一改

- 策略：加一个「余额支付」，手续费为 0。
- 状态机：加一个「已发货 → 申请退货 → 退货中」，看看要改几处。
- 责任链：把「限购」挪到「库存」前面，想一想为什么这样更省数据库查询。
- 适配器：再接一家「中通」，它的重量单位是「两」（50 克）。
