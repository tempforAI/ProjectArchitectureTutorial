# 2.2 分层架构范例（Java + Python）

对应正文：[第 2 章 2.2 分层架构：前台、后厨、仓库各管一摊](../../../chapters/02-macro/02-layered.md)

还是 2.1 那个电商「下单」，功能一模一样，但代码按**层**分好了工：

| 层 | Java 包 | Python 包 | 比喻 | 只负责 |
| --- | --- | --- | --- | --- |
| 表现层 | `controller` | `app/api` | 前台服务员 | HTTP：解析请求、调用业务层、把结果和错误翻译成 JSON 和状态码 |
| 业务层 | `service` | `app/services` | 后厨 | 下单规则：校验、扣库存、满 300 减 30、发通知、事务边界 |
| 数据访问层 | `repository` | `app/repositories` | 仓库管理员 | 存取数据（SQL），不做任何业务判断 |
| 领域对象 | `domain` | `app/domain` | 菜单上的菜 | 各层共用的商品、订单、业务异常 |

规则只有一条：**上层可以调用下层，下层不能反过来调用上层，也不能跳层**。
这条规则不是靠自觉，而是用工具自动检查：

- Java：[ArchUnit](https://www.archunit.org/) 测试 [`LayeredArchitectureTest.java`](java/src/test/java/com/example/layered/LayeredArchitectureTest.java)
- Python：[import-linter](https://import-linter.readthedocs.io/) 配置 [`.importlinter`](python/.importlinter)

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
uvicorn app.main:app --port 8000
pytest -q             # 业务层单元测试：3 passed
lint-imports          # 检查分层规则：Contracts: 3 kept, 0 broken.

# Java（JDK 17+，Maven 3.9）
cd java
mvn test              # 业务层单元测试 + ArchUnit 分层检查：Tests run: 5, Failures: 0
mvn spring-boot:run
```

## 一键体验

```bash
python scripts/demo.py                         # 测 Python 版
python scripts/demo.py http://localhost:8080   # 测 Java 版
```

客户端看到的结果（两个版本一致）：

```
1) 正常下单：请求依次经过 表现层 → 业务层 → 数据访问层
HTTP 200：订单 1，原价 598，优惠 30，应付 568

2) 业务错误：业务层只说「库存冲突」，由表现层翻译成 HTTP 409
HTTP 409：库存不足：显示器 只剩 2 件
库存（鼠标已回滚）： 机械键盘=8，无线鼠标=5，显示器=2

3) 参数错误 / 找不到
HTTP 400：购物车是空的
HTTP 404：商品不存在：99
```

**更值得看的是服务端控制台**，每一层都打印了自己做的事，你能看到一个请求是怎么一层层往下走、再一层层返回的（Java 版第一层显示为 `[controller]`，Python 版显示为 `[api]`）：

```
[controller] POST /orders 收到请求
  [service] 开始下单，用户 u1
  [repository] SELECT * FROM product WHERE id = 1
  [repository] UPDATE stock SET quantity = 8 WHERE product_id = 1
  [repository] INSERT INTO orders (id, user_id, total) VALUES (1, 'u1', 568)
  [service] 发短信给 u1
[controller] 返回 200，订单 1
[controller] POST /orders 收到请求
  [service] 开始下单，用户 u2
  [repository] SELECT * FROM product WHERE id = 2
  [repository] UPDATE stock SET quantity = 4 WHERE product_id = 2
  [repository] SELECT * FROM product WHERE id = 3
  [repository] ROLLBACK
[controller] 返回 409：库存不足：显示器 只剩 2 件
```

> 如果 Java 版控制台里中文显示成问号，是终端编码不是 UTF-8，启动前执行 `export LANG=C.UTF-8`（Windows 用 `chcp 65001`）。

## 亲手破坏一次分层，看工具怎么拦住你

**Java**：在 `OrderController` 里直接注入 `StockRepository` 查库存（跳过业务层），然后 `mvn test`：

```
[ERROR] LayeredArchitectureTest.layers Architecture Violation [Priority: MEDIUM] - Rule 'Layered architecture ...
where layer 'Repository' may only be accessed by layers ['Service'] ...' was violated (2 times):
Field <com.example.layered.controller.OrderController.stockRepository> has type <com.example.layered.repository.StockRepository>
Method <com.example.layered.controller.OrderController.stock(long)> calls method <com.example.layered.repository.StockRepository.findQuantity(long)>
[ERROR] Tests run: 5, Failures: 1, Errors: 0, Skipped: 0
```

**Python**：在 `app/api/__init__.py` 里加一行 `from app.repositories import StockRepository`，然后 `lint-imports`：

```
Broken contracts
----------------

表现层（api）不能直接 import 数据访问层（repositories）
---------------------------------------

app.api is not allowed to import app.repositories:

-   app.api -> app.repositories (l.17)
```

把这两个检查放进 CI（GitHub Actions、Jenkins），分层规则就不会随着时间慢慢腐烂。

## 目录结构

```
layered/
├── scripts/demo.py
├── java/src/main/java/com/example/layered/
│   ├── controller/OrderController.java     # 表现层：HTTP ⇄ 业务调用，错误码翻译
│   ├── service/OrderService.java           # 业务层：下单规则、事务边界
│   ├── service/ProductService.java         # 「污水池」示例：只是原样转交
│   ├── service/NotificationService.java
│   ├── repository/*.java                   # 数据访问层：只管存取
│   └── domain/*.java                       # 商品、订单、业务异常
├── java/src/test/java/com/example/layered/
│   ├── LayeredArchitectureTest.java        # ArchUnit 分层规则
│   └── OrderServiceTest.java               # 不启动 Spring 的业务层单元测试
└── python/
    ├── .importlinter                       # import-linter 分层规则
    ├── app/{api,services,repositories,domain}/__init__.py
    ├── app/main.py                         # 组装各层对象
    └── tests/test_order_service.py         # 业务层单元测试
```
