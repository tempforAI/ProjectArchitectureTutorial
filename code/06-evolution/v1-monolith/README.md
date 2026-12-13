# v1 单体：电商下单系统的第一天（Java + Python）

对应正文：[6.1 第一天：一个单体就够了](../../../chapters/06-evolution/01-day-one-monolith.md)

一个应用 + 一个数据库，功能包括：商品、库存、下单、支付回调，以及支付后的加积分、发短信、建物流单。
同一套接口分别用 **Java（Spring Boot 3）** 和 **Python（FastAPI）** 实现，**这套接口从 v1 到 v5 保持不变**。

| 接口 | 作用 |
| --- | --- |
| `GET /products` | 商品列表 |
| `GET /products/{id}` | 商品详情（含库存），返回 `source`（数据来源）和 `costMs`（耗时） |
| `POST /orders` | 下单：扣库存 + 生成待支付订单（同一个事务） |
| `GET /orders/{id}` | 订单详情，附带积分、短信条数、运单号 |
| `POST /payments/callback` | 支付回调：改订单状态（幂等）+ 加积分 + 发短信 + 建物流单 |
| `GET /users/{id}/points` | 用户积分 |

为了让后面几版的对比看得见，代码里模拟了三件事（都可以用环境变量调整）：

| 模拟 | 默认值 | 环境变量 |
| --- | --- | --- |
| 商品详情是「重查询」，每次 30 毫秒，数据库同时最多处理 10 个 | 30 ms / 10 | `DB_LATENCY_MS` / `DB_MAX_CONCURRENCY` |
| 调短信平台 | 300 ms | `SMS_LATENCY_MS` |
| 调物流公司接口 | 500 ms | `LOGISTICS_LATENCY_MS` |

## 一条命令启动

```bash
docker compose up --build
```

会启动 MySQL、Java 版（http://localhost:8080）和 Python 版（http://localhost:8000，接口文档在 http://localhost:8000/docs）。两个版本分别用 MySQL 里的 `shop_java` 和 `shop_python` 两个库。

## 不用 Docker 运行

不设置 `DB_URL` 时，Java 版默认用 **H2 内存数据库**，Python 版默认用 **SQLite 文件**（`python/shop.db`），什么都不用装：

```bash
# Java（JDK 17+，Maven 3.9）
cd java && mvn spring-boot:run

# Python（3.10+）
cd python && pip install -r requirements.txt && uvicorn app.main:app --port 8000
```

想连自己的 MySQL：

```bash
DB_URL="jdbc:mysql://localhost:3306/shop_java" DB_USER=shop DB_PASSWORD=shop mvn spring-boot:run
DB_URL="mysql+pymysql://shop:shop@localhost:3306/shop_python" uvicorn app.main:app --port 8000
```

## 一键体验

```bash
python scripts/demo.py                         # 测 Python 版
python scripts/demo.py http://localhost:8080   # 测 Java 版
```

实测输出（Java 版 + H2；Python 版 + SQLite、以及两个版本连 MySQL 8.4，结果都一样）：

```
======== 2) 商品详情（每次都查数据库） ========
  机械键盘 库存=100 来源=db 耗时=35.9 ms
  机械键盘 库存=100 来源=db 耗时=31.1 ms

======== 3) 下单：扣库存 + 生成待支付订单（同一个事务） ========
  订单号=1 金额=¥598.0 状态=UNPAID 耗时=13.3 ms

======== 4) 支付回调：改状态 + 加积分 + 发短信 + 建物流单（全部同步） ========
  - 加积分 +598                         0.7 ms
  - 发短信                            302.2 ms
  - 建物流单 SF1797169096134194        505.4 ms
  合计耗时 812.9 ms   ← 用户和支付平台要等这么久

======== 5) 支付平台重发了同一个回调（幂等） ========
  duplicate=True  重复的回调：这笔订单已经处理过了，直接返回成功  耗时=1.5 ms

======== 6) 查订单：积分、短信、物流单号都有了 ========
  状态=PAID 用户积分=598 短信条数=1 运单号=SF1797169096134194

======== 7) 抢购：限量球鞋库存 10 双，30 个人同时下单 ========
  抢购前库存=10  结果={'下单成功': 10, '库存不足': 20}  抢购后库存=0（不会是负数）
```

商品详情的压测基线（50 并发、8 秒，压测脚本在 [v2-redis/scripts/bench.py](../v2-redis/scripts/bench.py)）：

```
Java   版：QPS 336，平均 149.9 ms，P99 156.9 ms
Python 版：QPS 333，平均 151.3 ms，P99 242.3 ms
```

上限约等于 10 ÷ 0.03 ≈ 333 次每秒，这就是模拟出来的「数据库承载能力」。下一版加了 Redis 后再对比。

## 手动试一试

```bash
curl http://localhost:8000/products/1

curl -X POST http://localhost:8000/orders -H "Content-Type: application/json" \
     -d '{"userId":1001,"productId":1,"quantity":2}'

# 扮演支付平台：金额必须和订单金额一致
curl -X POST http://localhost:8000/payments/callback -H "Content-Type: application/json" \
     -d '{"orderId":1,"tradeNo":"WX0001","amount":598.00}'

curl http://localhost:8000/orders/1
```

## 目录结构

```
v1-monolith/
├── docker-compose.yml        # MySQL + Java 版 + Python 版
├── mysql/init.sql            # 建 shop_java、shop_python 两个库
├── scripts/demo.py           # 一键体验
├── java/src/main/java/com/example/shop/
│   ├── catalog/              # 商品模块：ProductService、ProductController
│   ├── inventory/            # 库存模块：InventoryService（带条件的 UPDATE 防超卖）
│   ├── order/                # 订单模块：OrderService（下单事务、markPaid 幂等）
│   ├── payment/              # 支付模块：PaymentService（支付回调）
│   ├── fulfillment/          # 履约模块：加积分、发短信、建物流单
│   └── common/               # 异常处理、示例数据、数据库承载能力模拟
└── python/app/
    ├── main.py               # 所有 HTTP 接口
    ├── catalog.py  inventory.py  orders.py  payment.py  fulfillment.py   # 和 Java 的包一一对应
    ├── db.py                 # 建表、示例数据、数据库承载能力模拟
    └── util.py  errors.py
```

模块之间只调用对方的 Service（函数），不直接改对方的表。6.4 节拆微服务时，就是沿着这几个目录切开。
