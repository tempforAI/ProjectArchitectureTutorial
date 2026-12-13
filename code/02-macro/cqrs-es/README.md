# CQRS + 事件溯源范例：写模型存事件，读模型靠投影，随时可回放重建（Java + Python）

对应正文：[第 2 章 2.8 CQRS 与事件溯源](../../../chapters/02-macro/08-cqrs-event-sourcing.md)

```
              命令端（写）                                       查询端（读）
  POST /orders           ┌──────────────┐                 ┌──────────────────────┐   GET /query/orders
  POST /orders/{id}/pay  │  Order 聚合根  │  追加事件        │ 投影器（后台线程）      │   GET /query/stats
  POST /orders/{id}/ship │ 回放 → 决定    │ ──────────┐    │  按序号逐个喂给投影     │ ←──────────────────
  POST /orders/{id}/cancel└──────────────┘           │    └───┬──────────────┬───┘
                                                     ▼        │              │
                                    ┌──────────────────────┐  ▼              ▼
                                    │ 事件存储 events.jsonl  │ 订单列表读模型   销售统计读模型
                                    │ 只追加，不改不删        │ （内存 Map）     （内存）
                                    │ 唯一的真相             │
                                    └──────────────────────┘  POST /admin/rebuild：清空读模型，从第 1 个事件重放
```

为了让你看清原理，这里**不用任何框架和中间件**：

- 事件存储就是一个只追加的 JSON Lines 文件（一行一个事件），带乐观并发控制（版本号不对就 409）。
- 读模型就是内存里的 Map，服务一重启就没了，但启动时会从事件文件自动回放回来。
- 投影在后台线程异步执行，可以用 `PROJECTION_DELAY_MS` 故意放慢，亲眼看到「最终一致」。

真实项目里：事件存储换成 **EventStoreDB** 或 PostgreSQL 表，读模型放到 MySQL / Elasticsearch / Redis，
Java 可以直接用 **Axon Framework**（聚合、命令总线、事件处理器、Axon Server 一整套）。

Java 版和 Python 版接口、事件格式完全一样，甚至可以读同一个事件文件。

## 接口一览

| 分类 | 接口 | 说明 |
| --- | --- | --- |
| 命令（写） | `POST /orders` `{"userId","items":[{"productId","quantity"}]}` | 下单，产生 `OrderPlaced`，返回订单号和版本 |
| 命令（写） | `POST /orders/{id}/pay` `{"amount","expectedVersion"?}` | 付款，金额必须等于订单金额，产生 `OrderPaid` |
| 命令（写） | `POST /orders/{id}/ship` `{"trackingNo","expectedVersion"?}` | 发货，必须已付款，产生 `OrderShipped` |
| 命令（写） | `POST /orders/{id}/cancel` `{"reason","expectedVersion"?}` | 取消，已发货不能取消；已付款的会带上退款金额 |
| 事件溯源 | `GET /orders/{id}/history` | 这个订单的全部事件 |
| 事件溯源 | `GET /orders/{id}/state?version=N` | 时光机：只回放前 N 个事件，看订单当时的样子 |
| 查询（读） | `GET /query/orders?userId=&status=` | 订单列表读模型 |
| 查询（读） | `GET /query/orders/{id}` | 单个订单的读模型（还没投影到时返回 404） |
| 查询（读） | `GET /query/stats` | 销售统计读模型：已付款单数、营收、退款、各商品销量 |
| 查询（读） | `GET /query/status` | 投影进度：事件存储有多少个，读模型处理到第几个，落后多少 |
| 管理 | `POST /admin/rebuild` | 清空所有读模型，从第 1 个事件重新回放 |
| 管理 | `POST /admin/projection-delay` `{"ms":1500}` | 调整投影延迟 |
| 管理 | `GET /admin/events`、`POST /admin/reset` | 看全部事件；清空全部数据（只为演示） |

商品目录是写死的：1 机械键盘 399 元，2 无线鼠标 129 元，3 显示器 1299 元。

## 一条命令启动

```bash
docker compose --profile java up --build       # Java 版
# 或者
docker compose --profile python up --build     # Python 版
```

## 不用 Docker，直接跑

```bash
# Java（JDK 17+，Maven 3.9+）
cd java
mvn -q package -DskipTests
java -jar target/cqrs-es-demo-1.0.0.jar                 # 默认 8080，事件文件在 data/events.jsonl

# Python（3.12）
cd python
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --port 8080
```

可用的环境变量：`PORT`（仅 Java，Python 用 uvicorn 的 `--port`）、`EVENT_FILE`、`PROJECTION_DELAY_MS`。

## 一键体验

```bash
python scripts/demo.py                       # 默认连 http://localhost:8080
python scripts/demo.py http://localhost:18230
```

实测输出（Java 版；Python 版除了时间戳和 `elapsedMs` 以外完全相同）：

```
=== 1. 最终一致：写成功了，读模型晚一点才看到 ===
  下单（命令端） -> 201 {"orderId": "ORD-1001", "version": 1, "events": ["OrderPlaced"]}
  马上查读模型 -> 404 {"detail": "读模型里还没有订单 ORD-1001（可能还没投影到，稍后再查）"}
  投影进度 -> 200 {"storeHead": 1, "projectedUpTo": 0, "lag": 1, "delayMs": 1500}
  2 秒后再查 -> 200 {"orderId": "ORD-1001", "userId": "alice", "status": "PLACED", "total": 657, "itemCount": 3, "summary": "机械键盘、无线鼠标", "updatedAt": "..."}

=== 2. 事件历史 + 时光机 ===
  付款 -> 200 {"orderId": "ORD-1001", "version": 2, "events": ["OrderPaid"]}
  发货 -> 200 {"orderId": "ORD-1001", "version": 3, "events": ["OrderShipped"]}
  ORD-1001 的完整历史：
    v1 OrderPlaced     {"userId": "alice", "items": [{"productId": 1, "name": "机械键盘", "price"
    v2 OrderPaid       {"amount": 657}
    v3 OrderShipped    {"trackingNo": "SF1234567890"}
  回到第 1 版时：status=PLACED　现在：status=SHIPPED, version=3

=== 3. 业务规则在写模型里：没付款不能发货 ===
  bob 下单 ORD-1002 -> 201 {"orderId": "ORD-1002", "version": 1, "events": ["OrderPlaced"]}
  直接发货 -> 422 {"detail": "当前状态是 PLACED，只有已付款的订单能发货"}

=== 4. 乐观并发：客服和用户同时操作 ===
  客服打开订单时看到的是第 1 版，正准备取消；同一时刻 bob 付了款
  bob 付款（基于第 1 版） -> 200 {"orderId": "ORD-1002", "version": 2, "events": ["OrderPaid"]}
  客服取消（也基于第 1 版） -> 409 {"detail": "版本冲突：你基于第 1 版做的决定，但订单 ORD-1002 已经是第 2 版了，请重新读取后再试"}
  客服刷新后基于第 2 版再取消 -> 200 {"orderId": "ORD-1002", "version": 3, "events": ["OrderCancelled"]}

=== 5. 两个读模型，各算各的 ===
  订单列表（alice 的订单）：
    ORD-1001 SHIPPED     657 元  机械键盘、无线鼠标 × 3 件
    ORD-1004 PLACED      129 元  无线鼠标 × 1 件
  销售统计 -> 200 {"paidOrders": 2, "cancelledOrders": 1, "revenue": 1455, "refunded": 1299, "soldByProduct": {"机械键盘": 3, "无线鼠标": 2}}

=== 6. 重建：清空读模型，从第 1 个事件重新回放 ===
  重建 -> 200 {"replayed": 9, "elapsedMs": 0.4, "projections": ["order-list", "sales-stats"]}
  重建后的销售统计 -> 200 {"paidOrders": 2, "cancelledOrders": 1, "revenue": 1455, "refunded": 1299, "soldByProduct": {"机械键盘": 3, "无线鼠标": 2}}
  重建前后完全一致：True
  事件存储里一共 9 个事件：OrderPlaced、OrderPaid、OrderShipped、OrderPlaced、OrderPaid、OrderCancelled、OrderPlaced、OrderPaid、OrderPlaced
```

## 再做两个小实验

**实验一：重启服务，读模型自己回来。** 跑完 demo 后停掉服务再启动，直接查 `GET /query/stats`，
数字和停之前一模一样。读模型在内存里，重启时已经丢了，是启动时从事件文件回放回来的。

**实验二：并发付款，只有一个成功。** 同时发 10 个付款请求（都不带 `expectedVersion`）：

```bash
for i in $(seq 1 10); do
  curl -s -o /dev/null -w "%{http_code}\n" -X POST localhost:8080/orders/ORD-1004/pay \
       -H 'Content-Type: application/json' -d '{"amount":129}' &
done; wait
```

实测 Java 和 Python 都是 1 个 200，其余 9 个是 422（它们读历史时已经看到 PAID 了）。
如果某个请求恰好和别人同时读到第 1 版，它会在追加时因为版本对不上得到 409。不管哪种，订单绝不会被付两次款。

## 代码导读

| 想看什么 | Java | Python |
| --- | --- | --- |
| 事件存储：只追加 + 版本检查 | `EventStore.java` | `app/event_store.py` |
| 聚合根：决定（返回事件）和应用（改状态）分开 | `Order.java` | `app/domain.py` |
| 命令处理四步：读历史 → 回放 → 决定 → 带版本追加 | `OrderCommandController.java` 的 `handle` | `app/main.py` 的 `_handle` |
| 两个投影 | `OrderListProjection.java`、`SalesStatsProjection.java` | `app/projections.py` |
| 投影器：异步、记位置、可重建 | `Projector.java` | `app/projections.py` 的 `Projector` |
| 查询端：只读读模型 | `QueryController.java` | `app/main.py` 的 `/query/*` |

## 和真实项目的差距

- **快照**：一个订单事件很多（几百上千个）时，每次回放都慢。做法是每隔 N 个事件存一份快照，从快照开始回放。
- **读模型持久化**：这里读模型在内存，真实项目放数据库，并且把「处理到第几个事件」和读模型放在同一个事务里更新。
- **跨进程投影**：这里投影和命令端在一个进程里。规模大了，事件会发到 Kafka，投影是独立的服务。
- **事件版本升级**：事件结构要改时，不能改旧事件，要写「升级器」（upcaster）在读的时候把旧格式转成新格式。Axon 内置了这个机制。
