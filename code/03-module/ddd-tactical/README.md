# 3.5 DDD 战术设计：用一个订单聚合讲透

对应正文：[第 3 章 3.5 DDD 战术设计](../../../chapters/03-module/05-ddd-tactical.md)

一个不依赖任何框架的订单聚合，把 DDD 战术设计里的几个「积木」都放进去了：

| 积木 | 本例中的类 | 它负责什么 |
| --- | --- | --- |
| 值对象 | `Money`、`OrderId`、`CustomerId`、`ProductId` | 不可变、按值比较、自己保证合法（金额不能为负、币种要一致） |
| 实体 | `OrderLine` | 有身份（在订单里按商品区分），数量可变，但只能通过订单修改 |
| 聚合根 | `Order` | 唯一入口，守住 6 条不变量，没有任何 public setter |
| 领域事件 | `OrderPlaced`、`OrderPaid`、`OrderCancelled` | 聚合记下「发生了什么」，保存成功后由应用服务发布 |
| 领域服务 | `PricingService` | 会员优惠：同时需要订单和顾客两个聚合的信息 |
| 仓储 | `OrderRepository`（接口在领域层）、`InMemoryOrderRepository`（实现在基础设施层） | 一次存取一整个聚合 |
| 应用服务 | `OrderApplicationService` | 一个用例一个方法：取出 → 调业务方法 → 保存 → 发事件；事务边界在这里 |

订单聚合守住的不变量：

1. 一个订单最多 20 种商品；同一种商品只占一行（重复加入就合并数量）；
2. 每行数量 1 到 99；
3. 下单时至少要有一行，应付金额不超过 5 万元；
4. 优惠不能超过商品总额（数量减少后优惠自动收缩）；
5. 只有草稿能改商品；只有已下单能支付，且支付金额必须等于应付金额；
6. 已支付的订单取消时要退款；已取消的订单不能再取消。

## 目录

```
java/                                       Maven 项目（JDK 17+，只有 JUnit 一个测试依赖）
  src/main/java/com/example/order/
    domain/          Money  Ids  OrderLine  Order  OrderStatus  DomainEvent  DomainException
                     Customer  PricingService  OrderRepository  CustomerRepository
    application/     OrderApplicationService  EventPublisher
    infrastructure/  InMemoryOrderRepository  InMemoryCustomerRepository  RecordingEventPublisher
    Demo.java
  src/test/java/com/example/order/          MoneyTest  OrderTest  OrderApplicationServiceTest（17 个测试）
python/                                     和 Java 完全对应（纯标准库 + pytest）
  order_ddd/domain.py  application.py  infrastructure.py
  demo.py
  tests/test_order.py                       14 个测试
```

注意依赖方向：`domain` 不依赖任何其他包；`application` 只依赖 `domain`；`infrastructure` 实现 `domain` 和 `application` 定义的接口。

## 怎么跑

**Java（JDK 17+，Maven 3.9+）**

```bash
cd java
mvn -q test
mvn -q compile exec:java
```

> Windows 终端中文乱码时，先执行 `chcp 65001`。

**Python（3.10+）**

```bash
cd python
python demo.py
pip install -r requirements.txt
python -m pytest -q
```

## 预期输出（订单号每次随机）

```
== 1. 金牌会员下单：同一商品加两次会合并，满 199 享 95 折
    📣 事件：OrderPlaced[orderId=O-0058a855, customerId=C1, payable=CNY 290.70, itemCount=4]
    挂耳咖啡 × 3 = CNY 177.00
    保温杯 × 1 = CNY 129.00
    总额 CNY 306.00，会员优惠 CNY 15.30，应付 CNY 290.70

== 2. 支付：金额必须和应付一致
  🛡️ 少付 1 分 → 被拒绝：支付金额 CNY 290.69 与应付金额 CNY 290.70 不一致
    📣 事件：OrderPaid[orderId=O-0058a855, amount=CNY 290.70]
  ✅ 支付成功，状态：已支付

== 3. 不变量：聚合根挡住所有不合法的修改
  🛡️ 已支付后再加商品 → 被拒绝：只有草稿订单能修改商品
  🛡️ 空订单直接提交 → 被拒绝：订单里至少要有一件商品
  🛡️ 单个商品买 100 件 → 被拒绝：单个商品数量必须在 1 到 99 之间：100
  🛡️ 优惠超过总额 → 被拒绝：优惠 CNY 3.00 不能超过商品总额 CNY 2.00
  🛡️ 一单 6 万元 → 被拒绝：单笔订单不能超过 CNY 50000.00，请拆单
  🛡️ 金额是负数 → 被拒绝：金额不能为负数：-1
  🛡️ 绕过聚合根直接清空订单行 → 被拒绝：lines() 返回的是只读列表

== 4. 取消已支付的订单：事件里会标记需要退款
    📣 事件：OrderCancelled[orderId=O-0058a855, reason=不想要了, refundNeeded=true]
  🛡️ 再取消一次 → 被拒绝：订单已经取消了

== 5. 值对象按值比较
  Money.cny(100).equals(Money.cny(100)) = true
  一共发布了 3 个领域事件
```

## 动手改一改

- 给订单加一条不变量：「虚拟商品（比如话费充值）不能和实物商品放在同一个订单里」。它该写在哪个类里？
- 加一个用例「修改收货地址」：只有发货前能改。需要新的值对象 `Address` 吗？
- 把 `InMemoryOrderRepository` 换成基于 SQLite 或 H2 的实现，`orders` 和 `order_lines` 两张表在一个事务里写。领域层需要改吗？
