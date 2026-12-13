# 2.1 单体架构范例（Java + Python）

对应正文：[第 2 章 2.1 单体架构：小饭馆的厨房](../../../chapters/02-macro/01-monolith.md)

一个最典型的单体电商「下单」系统：**一个进程、一个部署包、一个数据库**。
商品、库存、订单、通知、报表全部写在同一个应用里，下单流程是一串普通的函数调用：

```
校验商品 → 检查并扣减库存 → 计算金额（满 300 减 30）→ 保存订单 → 发短信通知
```

除了正常下单，范例还专门做了两个开关，让你亲眼看到单体的两个典型代价：

| 演示 | 接口 | 你会看到什么 |
| --- | --- | --- |
| 正常下单 | `POST /orders` | 一次请求、一个事务，几毫秒完成 |
| 库存不足 | `POST /orders` | 整个事务回滚，什么都不会被扣 |
| 代价一：故障传染 | `POST /admin/sms-broken?broken=true` | 短信服务挂了，下单也一起失败 |
| 代价二：资源争抢 | `GET /reports/sales?seconds=2` | 报表占着数据库锁，下单被拖慢到 2 秒 |

为了不依赖 MySQL，「数据库」是一个放在内存里的对象，用一把锁模拟数据库的表锁和事务回滚。

## 一条命令启动

```bash
docker compose up --build
```

- Java 版：http://localhost:8080
- Python 版：http://localhost:8000 （打开 http://localhost:8000/docs 可以在网页上点着试）

## 不用 Docker 运行

```bash
# Python（3.12）
cd python
pip install -r requirements.txt
uvicorn app.main:app --port 8000

# Java（JDK 17+，Maven 3.9）
cd java
mvn spring-boot:run            # 默认端口 8080，可以用环境变量 PORT 修改
```

## 一键体验

再开一个终端（只用 Python 标准库）：

```bash
python scripts/demo.py                         # 测 Python 版
python scripts/demo.py http://localhost:8080   # 测 Java 版
```

实际运行输出（Java 版和 Python 版结果一致，耗时会有差别）：

```
============================================================
1) 正常下单：一次请求在一个进程里走完全部步骤
============================================================
下单前库存： 机械键盘=10，无线鼠标=5，显示器=2
HTTP 200，耗时 2 ms
订单 1：原价 598，优惠 30，应付 568
下单后库存： 机械键盘=8，无线鼠标=5，显示器=2
已发通知： 给 u1 发短信：您的订单 1 已创建，应付 568 元

============================================================
2) 库存不足：整个事务回滚，什么都不会被扣
============================================================
HTTP 409：库存不足：显示器 只剩 2 件
库存没变： 机械键盘=8，无线鼠标=5，显示器=2

============================================================
3) 代价一：短信服务挂了，下单也跟着失败
============================================================
HTTP 503：短信服务不可用，下单失败（整个事务已回滚）
库存被回滚： 机械键盘=8，无线鼠标=5，显示器=2

============================================================
4) 代价二：报表很慢，下单也被拖慢（共用一个数据库）
============================================================
平时下单耗时：2 ms
报表结果： {'orders': 2, 'revenue': 667, 'costMs': 2000}
报表运行期间下单：HTTP 200，耗时 1812 ms  ← 被报表拖慢了
```

## 手动试一试

```bash
curl http://localhost:8000/products

curl -X POST http://localhost:8000/orders -H "Content-Type: application/json" \
     -d '{"userId":"u1","items":[{"productId":1,"quantity":2}]}'
# {"id":1,"userId":"u1","lines":[{"productId":1,"name":"机械键盘","price":299,"quantity":2}],
#  "amount":598,"discount":30,"total":568,"status":"CREATED"}

curl http://localhost:8000/orders/1
curl http://localhost:8000/notifications

# 打开「短信故障」开关，再下单试试
curl -X POST "http://localhost:8000/admin/sms-broken?broken=true"

# 一个终端跑报表（占着锁 5 秒），另一个终端赶紧下单，看看要等多久
curl "http://localhost:8000/reports/sales?seconds=5"

# 恢复初始数据
curl -X POST http://localhost:8000/admin/reset
```

## 目录结构

```
monolith/
├── docker-compose.yml
├── scripts/demo.py                   # 一键体验脚本
├── java/                             # Spring Boot 3
│   └── src/main/java/com/example/monolith/
│       ├── ShopApplication.java      # 入口
│       ├── ShopController.java       # 商品、下单、通知、报表全在这里
│       ├── Database.java             # 内存数据库 + 模拟的锁和事务回滚
│       └── ApiException.java
└── python/                           # FastAPI
    └── app/
        ├── main.py                   # 商品、下单、通知、报表全在这里
        └── database.py               # 内存数据库 + 模拟的锁和事务回滚
```

## 动手改一改

1. 把下单流程里「发短信」改成 `try/except`（`try/catch`）包住、失败只记日志，再跑一遍第 3 步。下单还会失败吗？这样做又丢掉了什么？
2. 想一想：如果要让「报表」不拖慢下单，在单体里有哪几种办法？（提示：读写分离的只读库、把报表挪到夜里跑、把报表拆成独立服务。）
