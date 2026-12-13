# 3.6 模块内部的分层：Spring Boot 和 FastAPI 各一个下单模块

配套正文：[chapters/03-module/06-module-layers.md](../../../chapters/03-module/06-module-layers.md)

同一个「下单」需求，两种语言各写一遍，每种语言里又有两种写法：

| 写法 | Java 入口 | Python 入口 | 规则写在哪 |
|---|---|---|---|
| 分层 + 充血模型 | `POST /api/orders` | `POST /api/orders` | `Order.addLine()` / `Order.add_line()` |
| 贫血模型 | `POST /api/anemic/orders` | `POST /api/anemic/orders` | `AnemicOrderService` / `place_order_anemic()` |

测试会对两个入口跑同一组场景，证明它们**对外行为完全一样**，差别只在代码组织。

## 需求

- 请求体 `{"items":[{"sku":"PEN","quantity":2}, ...]}`
- 格式校验（web 层 DTO 负责，失败回 **400**）：至少 1 行、最多 20 行、sku 不为空、单行数量 1~99
- 业务规则（领域层 `Order` 负责，失败回 **422**）：
  - 同一个 sku 合并成一行，**合并后**不能超过 99（每行 60 都合法，60+60 才违规，DTO 看不出来）
  - 总额不超过 5 万元
  - 商品必须存在
- 扣库存：`UPDATE ... WHERE stock >= ?` 原子扣减，库存不足回 422
- 事务：任何一步失败，前面扣掉的库存全部回滚，订单不落库

初始数据：中性笔 PEN 15 元库存 100，设计模式 BOOK 45 元库存 10，马克杯 MUG 39 元库存 **1**，电视机 TV 4999 元库存 50。

## 目录

```
java/src/main/java/com/example/layers/
├── web/                     Controller、DTO、GlobalExceptionHandler（400/422/404）
├── application/             OrderApplicationService：@Transactional 在这里
├── domain/                  Order（充血）、OrderLine、Product、仓储接口
├── infrastructure/          JdbcClient 实现的仓储
├── anemic/                  贫血写法：AnemicOrder 只有 getter/setter，规则全在 Service
└── pitfall/                 @Transactional 自调用失效的反例

python/app/
├── schemas.py               pydantic DTO（格式校验）
├── web.py                   路由、异常转状态码、一个请求一条连接
├── application.py           应用服务：with transaction(conn) 就是事务边界
├── domain.py                Order（充血）、仓储 Protocol，只用标准库
├── infrastructure.py        sqlite3 仓储、建表、transaction() 上下文
├── anemic.py                贫血写法
└── pitfall.py               事务边界放在仓储层的反例
```

## Java（Spring Boot 3.5.16，JDK 17+）

```bash
cd java
mvn test                       # 21 个测试
PORT=8080 mvn spring-boot:run  # 启动，H2 内存库，每次启动数据重置
```

另开一个终端：

```bash
# 正常下单：同款合并，总额 75.00
curl -s -X POST localhost:8080/api/orders -H 'Content-Type: application/json' \
  -d '{"items":[{"sku":"PEN","quantity":2},{"sku":"BOOK","quantity":1}]}'
# {"id":1,"status":"PLACED","totalCents":7500,"total":"75.00","lines":[...]}

# 格式不对：400
curl -s -X POST localhost:8080/api/orders -H 'Content-Type: application/json' \
  -d '{"items":[{"sku":"PEN","quantity":0}]}'
# {"code":"INVALID_REQUEST","message":"请求格式不对","fields":["items[0].quantity: 数量至少为 1"]}

# 业务不允许：422，并且笔的库存被回滚
curl -s -X POST localhost:8080/api/anemic/orders -H 'Content-Type: application/json' \
  -d '{"items":[{"sku":"PEN","quantity":2},{"sku":"MUG","quantity":5}]}'
# {"code":"INSUFFICIENT_STOCK","message":"马克杯 库存不足","fields":[]}

curl -s localhost:8080/api/orders/1
```

测试说明：

| 测试类 | 测什么 |
|---|---|
| `OrderDomainTest`（6 个） | 只测 `Order`，不启动 Spring，毫秒级 |
| `OrderLayersTest`（13 个） | MockMvc 打两个入口：正常、400、合并超限、总额超限、商品不存在、**回滚**、查询 |
| `SelfInvocationPitfallTest`（2 个） | 自调用时第一件库存停在 98（没回滚）；经过代理调用时回到 100 |

## Python（FastAPI 0.168.0，Python 3.10+）

```bash
cd python
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

pytest -q            # 18 passed
python demo.py       # 进程内调用两个入口各 5 次，不占端口
uvicorn app.main:app --port 8000   # 真正起服务，curl 命令同上，把 8080 换成 8000
```

`python demo.py` 预期输出（两段完全一样）：

```
== /api/orders
  正常下单：201 120.00，笔库存 95
  数量 0：400 INVALID_REQUEST，笔库存 95
  同款 60+60：422 LINE_QUANTITY_LIMIT，笔库存 95
  11 台电视：422 TOTAL_LIMIT，笔库存 95
  杯子库存不足：422 INSUFFICIENT_STOCK，笔库存 95
== /api/anemic/orders
  ...（同上）
两种写法的输出应该完全一样；最后一行笔库存仍是 95，说明杯子失败时笔的扣减被回滚了。
```

注意 FastAPI 默认对格式错误回 422，`web.py` 里改成了 400，把 422 留给「格式对但业务不允许」，和 Java 版一致。

## 自己动手

1. 把 `OrderApplicationService.placeOrder` 上的 `@Transactional` 删掉，再跑 `OrderLayersTest`，看哪个测试红了、笔的库存停在多少。
2. 新增需求「VIP 客户总额上限 10 万」。分别在充血版和贫血版里改，数一数各要改几个文件、几处地方。
3. 写一个 `ImportOrderJob`（模拟批量导入），复用下单逻辑。充血版可以直接构造 `PlaceOrderCommand`；贫血版要先伪造一个 `PlaceOrderRequest`，体会 Service 被 web DTO 绑住的感觉。
