# 幂等范例：同一个请求来两次怎么办（Java + Python）

对应正文：[第 5 章 5.3 幂等](../../../chapters/05-distributed/03-idempotency.md)

同一套接口，分别用 **Java（Spring Boot 3）** 和 **Python（FastAPI）** 实现，演示四种最常用的幂等手段：

| 手段 | 接口 | 关键代码 | Java | Python（`app/main.py`） |
| --- | --- | --- | --- | --- |
| ❌ 反面教材：先查再插 | `POST /orders/naive` | `SELECT` 没查到 → `INSERT` | `OrderService#createOrderNaive` | 第 1 部分 |
| 幂等键 + 唯一索引 | `POST /orders`（请求头 `Idempotency-Key`） | 唯一索引 `uk_orders_request_id`，冲突时返回第一次的结果 | `OrderService#createOrder` | 第 1 部分 |
| Token 机制 | `POST /tokens` 领令牌，`POST /orders/submit`（请求头 `X-Order-Token`） | Redis `DEL` 返回 1 才继续 | `TokenService` | 第 2 部分 |
| 状态机防重 | `POST /orders/{id}/pay`、`POST /orders/{id}/cancel` | `UPDATE ... WHERE id = ? AND status = 'CREATED'` | `OrderService#transit` | 第 3 部分 |
| 消息消费去重 | `POST /mq/points`（`?dedup=false` 关闭去重做对比） | 消费记录表主键 + 和业务放在同一个事务 | `PointsConsumer` | 第 4 部分 |

辅助接口：`GET /orders/count`（两张订单表各有多少行）、`GET /users/{id}/points`、`POST /reset`（清空所有数据）。

存储：**Redis** 存令牌；数据库用应用内置的内存数据库（Java 用 H2 的 MySQL 兼容模式，Python 用 SQLite），
唯一索引、条件更新、事务的行为和 MySQL 一致，换成 MySQL 只需要改连接配置。表结构见 [schema.sql](java/src/main/resources/schema.sql)。

## 一条命令启动

```bash
docker compose up --build
```

- Java 版：http://localhost:8080
- Python 版：http://localhost:8000 （打开 http://localhost:8000/docs 可以在网页上点着试）

## 一键体验所有效果

再开一个终端（只用 Python 标准库）：

```bash
python scripts/demo.py                         # 测 Python 版
python scripts/demo.py http://localhost:8080   # 测 Java 版
```

脚本会用多线程**同时**发出一模一样的请求，模拟用户连点、网关重试、消息重投。实际输出（两个版本一样）：

```
==================================================================
1) 没做幂等：先查有没有、没有再插入。同一个幂等键，10 个请求同时到
==================================================================
   返回的订单号：[1, 2, 3, 4, 5, 6, 7, 8, 9, 10]
   数据库里的订单数：10  ← 应该是 1，结果重复下单了！

==================================================================
2) 幂等键 + 唯一索引：同一个幂等键，10 个请求同时到
==================================================================
   HTTP 状态码：{200: 9, 201: 1}（201 = 第一次创建，200 = 重复请求）
   返回的订单号：[1]  ← 大家拿到的是同一个订单
   数据库里的订单数：1

==================================================================
3) Token 机制：领一个令牌，然后连点 5 次「提交订单」
==================================================================
   领到令牌：d85b811d9921...
   HTTP 201：下单成功
   HTTP 409：重复提交或令牌已过期，请刷新页面重试
   HTTP 409：重复提交或令牌已过期，请刷新页面重试
   HTTP 409：重复提交或令牌已过期，请刷新页面重试
   HTTP 409：重复提交或令牌已过期，请刷新页面重试

==================================================================
4) 状态机：支付平台对订单 1 的支付回调，同时来了 5 次
==================================================================
   HTTP 200：支付成功
   HTTP 200：这个订单已经支付过了，直接返回成功（幂等）
   HTTP 200：这个订单已经支付过了，直接返回成功（幂等）
   HTTP 200：这个订单已经支付过了，直接返回成功（幂等）
   HTTP 200：这个订单已经支付过了，直接返回成功（幂等）
   支付之后再取消：HTTP 409：订单状态是 PAID，不能取消

==================================================================
5) 消息消费去重：「给用户 1 加 100 积分」这条消息被重复投递了 3 次
==================================================================
   不去重：积分 = 300  ← 应该是 100，多加了 200
   处理：积分已增加
   跳过：这条消息已经处理过了，跳过（但要正常确认，不然会一直重投）
   跳过：这条消息已经处理过了，跳过（但要正常确认，不然会一直重投）
   去重后：积分 = 100
```

## 手动试一试

```bash
# 同一个幂等键发两次：第一次 201，第二次 200 且 orderId 一样
curl -i -X POST http://localhost:8000/orders -H "Content-Type: application/json" \
     -H "Idempotency-Key: abc-123" -d '{"userId":1,"productId":100,"amount":99}'

# Token：先领，再用；同一个令牌第二次用会得到 409
TOKEN=$(curl -s -X POST http://localhost:8000/tokens | python -c "import sys,json;print(json.load(sys.stdin)['token'])")
curl -X POST http://localhost:8000/orders/submit -H "Content-Type: application/json" \
     -H "X-Order-Token: $TOKEN" -d '{"userId":1,"productId":100,"amount":99}'

# 状态机：支付两次，第二次返回「已经支付过了」
curl -X POST http://localhost:8000/orders/1/pay
curl -X POST http://localhost:8000/orders/1/pay

# 消息去重：同一个 messageId 发两次，积分只加一次
curl -X POST http://localhost:8000/mq/points -H "Content-Type: application/json" \
     -d '{"messageId":"m-1","userId":1,"points":100}'
```

## 不用 Docker 运行

先自己启动一个 Redis（端口 6379），然后：

```bash
# Python（3.10+）
cd python && pip install -r requirements.txt && uvicorn app.main:app --port 8000

# Java（JDK 17+，Maven 3.9）
cd java && mvn spring-boot:run
```

Redis 不在本机 6379 时：Python 设置环境变量 `REDIS_URL=redis://主机:端口/0`，Java 设置 `REDIS_HOST`、`REDIS_PORT`，端口用 `PORT`。

## 目录结构

```
idempotency/
├── docker-compose.yml
├── scripts/demo.py                    # 一键体验脚本（多线程并发发请求）
├── java/
│   ├── pom.xml
│   └── src/main/
│       ├── resources/schema.sql       # 表结构：唯一索引、消费记录表
│       └── java/com/example/idempotency/
│           ├── OrderService.java      # 幂等键 + 唯一索引、先查再插（反例）、状态机
│           ├── TokenService.java      # Token 机制
│           ├── PointsConsumer.java    # 消息消费去重（@Transactional）
│           └── ApiController.java     # 所有 HTTP 接口
└── python/
    ├── requirements.txt
    └── app/main.py                    # 所有功能，按 1~4 分段
```
