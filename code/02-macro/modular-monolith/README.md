# 2.3 模块化单体范例（Java + Python）

对应正文：[第 2 章 2.3 模块化单体：一个厨房里分出独立的灶台](../../../chapters/02-macro/03-modular-monolith.md)

还是那个电商「下单」，还是**一个进程、一个数据库、一次部署**。变化在于代码不再按「技术层」切，而是按**业务**切成几个模块，每个模块像一个独立的灶台：

| 模块 | 公开给别人用的 | 自己藏起来的 | 自己的表 |
| --- | --- | --- | --- |
| catalog 商品目录 | `CatalogApi`、`ProductView` | `internal` 里的查询实现 | `catalog_product` |
| inventory 库存 | `InventoryApi`、`InsufficientStockException` | `internal` 里的扣减 SQL | `inventory_stock` |
| order 订单 | 只有一个事件 `OrderPlaced` | 下单流程、订单表读写 | `orders_order`、`orders_line` |
| notification 通知 | 什么都不公开 | 订阅 `OrderPlaced` 发短信 | `notification_sms` |
| admin | 演示用：重置数据、查看与重发事件 | | |

三条规矩：

1. **只能走公开接口**：order 想扣库存，只能调 `InventoryApi.reserve()`，不能碰 inventory 的 `internal` 包，更不能直接写 `inventory_stock` 表。
2. **能广播就别直接调**：下单成功后，order 不调用通知模块，而是发布 `OrderPlaced` 事件。以后加「积分」「通知仓库」，order 一行都不用改。
3. **规矩由工具检查**：Java 用 [Spring Modulith](https://spring.io/projects/spring-modulith) 的 `ApplicationModules.verify()`，Python 用 [import-linter](https://import-linter.readthedocs.io/)。

两个版本的对应关系：

| 概念 | Java（Spring Boot 3.5 + Spring Modulith 1.4） | Python（FastAPI） |
| --- | --- | --- |
| 模块 | `com.example.shop` 下的每个直接子包 | `shop` 下的每个子包 |
| 公开接口 | 模块根包里的 public 类型 | 子包 `__init__.py` 里的名字 |
| 内部实现 | `internal` 子包 | 下划线开头的 `_internal.py` |
| 事件总线 | `ApplicationEventPublisher` + `@ApplicationModuleListener` | `shop/shared/events.py`（约 100 行，仿照 Spring Modulith） |
| 事件登记表 | `event_publication`（spring-modulith-starter-jdbc 自动建） | `event_publication`（自己建） |
| 边界检查 | `ModularityTest` 里的 `verify()` | `.importlinter` 里的三份契约 |
| 数据库 | H2 内存库 | SQLite 内存库 |

## 一条命令启动

```bash
docker compose up --build
```

- Java 版：http://localhost:8080
- Python 版：http://localhost:8000 （http://localhost:8000/docs 可以在网页上点着试）

## 不用 Docker 运行

```bash
# Python（3.12）
cd python
pip install -r requirements.txt -r requirements-dev.txt
uvicorn shop.main:app --port 8000
pytest -q             # 模块协作测试：3 passed
lint-imports          # 模块边界检查：Contracts: 3 kept, 0 broken.

# Java（JDK 17+，Maven 3.9）
cd java
mvn test              # 模块边界检查 + 生成模块文档：Tests run: 2, Failures: 0
mvn spring-boot:run
```

> 如果 Java 版控制台里中文显示成问号，是终端编码不是 UTF-8，启动前执行 `export LANG=C.UTF-8`（Windows 用 `chcp 65001`）。

## 一键体验

```bash
python scripts/demo.py                         # 测 Python 版
python scripts/demo.py http://localhost:8080   # 测 Java 版
```

客户端看到的结果（两个版本一致）：

```
1) 正常下单：order 模块发布 OrderPlaced 事件，notification 模块收到后发短信
HTTP 200：订单 1，应付 568
短信： ['给 u1 发短信：您的订单 1 已创建，应付 568 元']

2) 库存不足：扣库存、写订单、登记事件在同一个事务里，一起回滚
HTTP 409：库存不足：商品 3 只剩 2 件
库存（鼠标没被扣）： {'1': 8, '2': 5, '3': 2}
待处理事件： []

3) 短信服务挂了：下单照样成功，事件留在登记表里，不会丢
HTTP 200：订单 2，应付 99
待处理事件：1 个，类型 ['OrderPlaced']
短信（还是只有 1 条）： 1

4) 修好短信服务，把没处理的事件重发一次
重发： {'resubmitted': 1}
短信： ['给 u1 发短信：您的订单 1 已创建，应付 568 元', '给 u3 发短信：您的订单 2 已创建，应付 99 元']
待处理事件： []
```

服务端控制台（Java 版在第 3 步还会多打印一段异常堆栈，那是 Spring 在报告「异步监听器失败了」，属于预期）：

```
[notification] 已给 u1 发短信：您的订单 1 已创建，应付 568 元
[notification] 短信服务不可用，订单 2 的短信稍后重发
[notification] 已给 u3 发短信：您的订单 2 已创建，应付 99 元
```

注意第 3 步：在 2.1 的单体里，短信挂了会让整个下单回滚，用户看到 503；这里下单照样成功，短信晚一点补发。原因是：

- 事件和订单**在同一个本地事务里**写进 `event_publication` 表（要么都有，要么都没有）；
- 事务提交以后，监听器才在**另一个线程、另一个事务**里执行；
- 监听器成功了，这条登记才标记为完成。失败的留在表里，`POST /admin/events/resubmit` 把它们重新投递一次。真实项目里可以做成定时任务，Spring Modulith 也可以配置成重启时自动重发。

这就是常说的 **Outbox（发件箱）模式** 的进程内版本。

## 亲手破坏一次边界，看工具怎么拦住你

**Java**：把 `inventory/internal/InventoryService` 改成 public，再在 `OrderManagement` 里直接注入它（绕过 `InventoryApi`），然后 `mvn test`：

```
[ERROR] com.example.shop.ModularityTest.模块边界没有被破坏 -- Time elapsed: 0.722 s <<< ERROR!
- Module 'order' depends on non-exposed type com.example.shop.inventory.internal.InventoryService within module 'inventory'!
（同一句会重复几次：字段、构造参数、每处方法调用各算一次）
[ERROR] Tests run: 2, Failures: 0, Errors: 1, Skipped: 0
```

**Python**：在 `shop/order/_internal.py` 里 `from shop.inventory._internal import stock_levels`，再在 `shop/catalog/_internal.py` 里 `from shop.order import OrderPlaced`，然后 `lint-imports`：

```
下划线开头的 _internal 是模块私有的：只有本模块自己能 import
---------------------------------------

Private modules may only be imported from within their parent package:

- shop.order._internal -> shop.inventory._internal (l.11)

模块之间只能单向依赖：上层可以用下层，下层不许反过来用上层
-----------------------------

shop.catalog is not allowed to import shop.order:

- shop.catalog._internal -> shop.order (l.7)
```

## 看看 Spring Modulith 眼里的模块

`mvn test` 会打印每个模块的信息，并在 `java/target/spring-modulith-docs/` 下生成 PlantUML 模块关系图（`components.puml`）和每个模块的说明文档。打印的内容类似：

```
# Order
> Logical name: order
> Base package: com.example.shop.order
> Spring beans:
  o ….internal.OrderController
  o ….internal.OrderManagement
```

## 目录结构

```
modular-monolith/
├── scripts/demo.py
├── java/src/main/java/com/example/shop/
│   ├── catalog/      CatalogApi, ProductView         + internal/
│   ├── inventory/    InventoryApi, InsufficientStock + internal/
│   ├── order/        OrderPlaced（事件）              + internal/OrderManagement（下单）
│   ├── notification/                                 internal/SmsNotifier（订阅事件）
│   └── admin/        重置、查看与重发事件
├── java/src/main/resources/{schema.sql,data.sql}     # 每个模块一组带前缀的表
├── java/src/test/java/com/example/shop/ModularityTest.java
└── python/
    ├── .importlinter                                 # 三份边界契约
    ├── shop/{catalog,inventory,order,notification,admin}/{__init__.py,_internal.py}
    ├── shop/shared/{db.py,events.py,reset.py}        # 只放技术代码
    ├── shop/main.py                                  # 组装各模块的路由
    └── tests/test_modules.py
```
