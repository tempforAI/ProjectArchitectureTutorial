# 2.4 六边形架构范例（Java + Python）

对应正文：[第 2 章 2.4 六边形架构 / 整洁架构：让业务核心不依赖任何工具](../../../chapters/02-macro/04-hexagonal-clean.md)

还是电商「下单」，但代码按**由内而外**组织：业务核心在中间，什么框架、数据库都不认识；外面的世界通过**端口**（接口）和**适配器**（实现）接进来。

```
             入站适配器                     业务核心                        出站适配器
  HTTP ──▶  Web 控制器  ──▶ [入站端口] 下单用例 ──▶ [出站端口] ──▶  内存 / 数据库 / 短信
            （FastAPI、Spring MVC）    PlaceOrderUseCase   ProductRepository   InMemory*、Jdbc*、Sqlite*
                                       领域对象 Order      StockRepository     ConsoleSmsNotifier
                                       （满 300 减 30）    OrderRepository
                                                           Notifier、Transactions
```

| 部分 | Java 包 | Python 模块 | 能依赖谁 |
| --- | --- | --- | --- |
| 领域 | `domain` | `shop/domain.py` | 只有语言标准库 |
| 应用层（用例 + 端口） | `application`、`application.port.in`、`application.port.out` | `shop/application/` | 领域 |
| 入站适配器 | `adapter.in.web` | `shop/adapters/web.py` | 应用层、领域、Web 框架 |
| 出站适配器 | `adapter.out.memory`、`adapter.out.jdbc`、`adapter.out.sms` | `shop/adapters/memory.py`、`sqlite.py`、`sms.py` | 应用层、领域、数据库驱动 |
| 组装根 | `config` | `shop/main.py` | 所有人（唯一认识全部适配器的地方） |

## 一条命令启动

```bash
docker compose up --build                  # 内存适配器
STORAGE=db docker compose up --build       # 数据库适配器
```

## 不用 Docker 运行

```bash
# Python（3.12）
cd python
pip install -r requirements.txt -r requirements-dev.txt
uvicorn shop.main:app --port 8000                   # 内存适配器（默认）
STORAGE=db uvicorn shop.main:app --port 8000        # SQLite 适配器，数据存在 python/data/shop.db
pytest -q             # 领域测试 + 用例测试（内存、SQLite 各跑一遍）：9 passed
lint-imports          # 依赖方向检查：Contracts: 3 kept, 0 broken.

# Java（JDK 17+，Maven 3.9）
cd java
mvn test              # 领域测试 + 用例测试（内存、H2 各跑一遍）+ ArchUnit：Tests run: 11, Failures: 0
mvn spring-boot:run                                 # 内存适配器（默认）
STORAGE=db mvn spring-boot:run                      # H2 文件库适配器，数据存在 java/data/
```

Windows 的 PowerShell 设置环境变量用 `$env:STORAGE="db"`。

> 如果 Java 版控制台里中文显示成问号，是终端编码不是 UTF-8，启动前执行 `export LANG=C.UTF-8`（Windows 用 `chcp 65001`）。

## 一键体验

```bash
python scripts/demo.py                         # 测 Python 版
python scripts/demo.py http://localhost:8080   # 测 Java 版
```

插内存适配器（`STORAGE=memory`）时：

```
当前插上的存储适配器：memory（订单仓储实现类：InMemoryOrderRepository）

1) 正常下单：Web 适配器 → 下单用例 → 出站端口 → 存储适配器
HTTP 200：订单 1，原价 598，优惠 30，应付 568

2) 库存不足：业务核心判断「不够」，事务端口负责回滚
HTTP 409：库存不足：显示器 只剩 2 件
库存（鼠标已回滚）： 机械键盘=8，无线鼠标=5，显示器=2

3) 参数错误 / 找不到：业务异常由 Web 适配器翻译成状态码
HTTP 400：购物车是空的
HTTP 404：商品不存在：99
查询订单 1：HTTP 200，用户 u1，应付 568
```

换成数据库适配器（`STORAGE=db`）再跑，**除了第一行，输出一字不差**：

```
当前插上的存储适配器：db（订单仓储实现类：JdbcOrderRepository）       ← Java 版
当前插上的存储适配器：db（订单仓储实现类：SqliteOrderRepository）      ← Python 版
```

服务端控制台里，短信适配器打印：

```
[sms] 给 u1 发短信：订单 1 已创建，应付 568 元
```

### 那换适配器到底有什么区别？重启一下就知道了

跑完上面的 demo，重启服务（存储方式不变），然后：

```bash
python scripts/demo.py http://localhost:8080 after-restart
```

```
数据库适配器：查询订单 1：HTTP 200，用户 u1，应付 568      ← 数据在文件里，重启后还在
内存适配器：  查询订单 1：HTTP 404，订单不存在：1           ← 数据在内存里，重启就没了
```

对外行为由业务核心决定，存储的特性由适配器决定。两件事被干净地分开了。

## 同一组测试，插两种适配器各跑一遍

`PlaceOrderServiceTest.java` 和 `tests/test_place_order.py` 用**参数化测试**，把同一组用例测试分别接到内存适配器和数据库适配器上：

```
PlaceOrderServiceTest
  ✔ 下单成功_扣库存_保存订单_发通知  [内存适配器] [H2 数据库适配器]
  ✔ 库存不足_整单回滚_不发通知        [内存适配器] [H2 数据库适配器]
  ✔ 商品不存在                        [内存适配器] [H2 数据库适配器]
```

注意这些测试**没有启动 Spring，也没有启动 FastAPI**：业务核心就是普通对象，`new` 出来、插上适配器就能测。

## 亲手破坏一次规矩，看工具怎么拦住你

**Java**：图省事，在 `PlaceOrderService.placeOrder` 上加 Spring 的 `@Transactional`，然后 `mvn test`：

```
[ERROR] HexagonalArchitectureTest.业务核心不依赖框架 Architecture Violation [Priority: MEDIUM] -
Rule 'no classes that reside in any package ['..domain..', '..application..'] should depend on classes
that reside in any package ['org.springframework..', 'java.sql..', 'javax.sql..', 'jakarta..']' was violated (3 times):
Method <com.example.shop.application.PlaceOrderService.placeOrder(java.lang.String, java.util.List)>
is annotated with <org.springframework.transaction.annotation.Transactional> in (PlaceOrderService.java:0)
[ERROR] Tests run: 11, Failures: 1, Errors: 0, Skipped: 0
```

**Python**：在用例里 `import sqlite3`，再让 Web 适配器直接 import SQLite 适配器，然后 `lint-imports`：

```
适配器之间互不依赖
---------
shop.adapters.web is not allowed to import shop.adapters.sqlite:
- shop.adapters.web -> shop.adapters.sqlite (l.13)

业务核心（domain + application）不依赖 Web 框架和数据库驱动
------------------------------------------
shop.application is not allowed to import sqlite3:
-   shop.application.services -> sqlite3 (l.9)
```

## 目录结构

```
hexagonal/
├── scripts/demo.py
├── java/src/main/java/com/example/shop/
│   ├── domain/                Order（满减规则）、OrderLine、Product、DomainException
│   ├── application/
│   │   ├── port/in/           PlaceOrderUseCase、ShopQueries          ← 入站端口
│   │   ├── port/out/          ProductRepository、StockRepository、OrderRepository、Notifier、Transactions ← 出站端口
│   │   └── PlaceOrderService、QueryService                            ← 用例，没有 Spring 注解
│   ├── adapter/in/web/        OrderController                         ← 入站适配器
│   ├── adapter/out/memory/    InMemory*                               ← 出站适配器：内存
│   ├── adapter/out/jdbc/      Jdbc*                                   ← 出站适配器：H2 / 任意关系库
│   ├── adapter/out/sms/       ConsoleSmsNotifier                      ← 出站适配器：短信
│   └── config/                ShopConfig（按 STORAGE 选适配器）、AdminController
├── java/src/test/java/com/example/shop/
│   ├── domain/OrderTest.java
│   ├── application/PlaceOrderServiceTest.java   # 同一组测试，内存和 H2 各跑一遍
│   └── HexagonalArchitectureTest.java           # ArchUnit：onionArchitecture + 核心不依赖框架
└── python/
    ├── .importlinter
    ├── shop/domain.py
    ├── shop/application/{ports.py,services.py}
    ├── shop/adapters/{web.py,memory.py,sqlite.py,sms.py}
    ├── shop/main.py                             # 组装根
    └── tests/{test_domain.py,test_place_order.py}
```
