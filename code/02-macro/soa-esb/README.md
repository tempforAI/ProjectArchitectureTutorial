# 2.5 SOA 与 ESB 范例（Java + Python）

对应正文：[第 2 章 2.5 SOA 与 ESB：大企业的「总调度台」](../../../chapters/02-macro/05-soa-esb.md)

这次不再是一个程序了。下单涉及**三个独立运行的进程**：

| 进程 | 扮演 | 说什么话 | Java（`ROLE=`） | Python（模块） | 端口 Java / Python |
| --- | --- | --- | --- | --- | --- |
| ERP 库存系统 | 公司十年前买的老系统 | 只懂 **XML**（模仿 SOAP 风格，出错返回 `<fault>`） | `erp` | `soa.erp_service` | 8082 / 8002 |
| 企业服务总线 ESB | 总调度台 | 两头都懂：**JSON ⇄ XML** | `bus` | `soa.bus` | 8080 / 8000 |
| 订单系统 | 新做的系统 | 只懂 **JSON** | `order` | `soa.order_service` | 8081 / 8001 |

```
客户端 ──JSON──▶ 订单系统 ──JSON──▶ 总线 ──XML──▶ ERP
                              （查路由表、翻译、记日志、限流）
```

订单系统只知道总线的地址，只会说「我要调 `inventory.reserve`」。ERP 在哪、说什么协议、操作叫什么，全写在总线的**路由表**里：

```
inventory.getProduct → 系统 erp，协议 xml，操作 getProduct
inventory.reserve    → 系统 erp，协议 xml，操作 reserve
inventory.release    → 系统 erp，协议 xml，操作 release（补偿：把库存还回去）
端点表：erp → http://localhost:8082/erp
```

总线还有两个可以调的参数：`BUS_WORKERS`（同时处理几个调用，默认 2），ERP 的 `ERP_DELAY_MS`（老系统每次调用多慢，默认 200 毫秒）。

## 一条命令启动

```bash
docker compose up --build
```

## 不用 Docker 运行（开三个终端）

```bash
# Python（3.12）
cd python
pip install -r requirements.txt -r requirements-dev.txt
uvicorn soa.erp_service:app --port 8002
uvicorn soa.bus:app --port 8000
uvicorn soa.order_service:app --port 8001
pytest -q                 # XML 转换、ERP、订单补偿：4 passed

# Java（JDK 17+，Maven 3.9）
cd java
mvn package               # XML 转换测试：Tests run: 2, Failures: 0
ROLE=erp   java -jar target/soa-shop-1.0.0.jar
ROLE=bus   java -jar target/soa-shop-1.0.0.jar
ROLE=order java -jar target/soa-shop-1.0.0.jar
```

Windows 的 PowerShell 设置环境变量用 `$env:ROLE="erp"`。

> 如果 Java 版控制台里中文显示成问号，是终端编码不是 UTF-8，启动前执行 `export LANG=C.UTF-8`（Windows 用 `chcp 65001`）。

## 一键体验

```bash
python scripts/demo.py           # 测 Python 版（8000 / 8001 / 8002）
python scripts/demo.py java      # 测 Java 版（8080 / 8081 / 8082）
```

输出（两个版本一致，毫秒数会有出入）：

```
1) 正常下单：订单系统说 JSON，总线翻译成 XML 交给 ERP
HTTP 200：订单 1，原价 598，优惠 30，应付 568
    总线日志：inventory.getProduct   JSON→XML  HTTP 200  204ms
    总线日志：inventory.reserve      JSON→XML  HTTP 200  206ms

2) 库存不足：没有共享数据库，只能靠「补偿」把扣掉的库存还回去
HTTP 409：库存不足：显示器 只剩 2 件
    总线日志：inventory.getProduct   JSON→XML  HTTP 200  204ms
    总线日志：inventory.reserve      JSON→XML  HTTP 200  208ms
    总线日志：inventory.getProduct   JSON→XML  HTTP 200  202ms
    总线日志：inventory.reserve      JSON→XML  HTTP 200  202ms
    总线日志：inventory.release      JSON→XML  HTTP 200  202ms
    通过总线查鼠标库存：5（已经还回去了）

3) 运行时改路由：ERP 搬家了，只改总线上的一个地址
地址填错了：HTTP 503：下单失败：后端系统不可达：erp   ← 改一处，所有调用方一起受影响
改回正确地址：HTTP 200：订单 2，订单系统一行代码没改

4) 瓶颈：6 个订单同时到达，总线只有 2 个工人
成功 6 单，总耗时约 1254 ms，总线上最多同时有 4 个调用在排队
    单独下一单约 400 ms（两次 ERP 调用）。6 单一起来，总线一次只处理 2 个调用，其余排队：
    总线的处理能力，就是全公司系统间调用的上限

5) 总线挂了：所有系统都好好的，但谁也调不通谁
下单：HTTP 503：下单失败：总线不可用
绕过总线直接问 ERP：HTTP 200 <product><productId>1</productId><name>机械键盘</name><price>299</price><stock>1</stock></product>
总线恢复。总线是整个公司的单点：它要高可用、要集群，否则一挂全挂。
```

第 4 步的耗时：Python 版约 1.25 秒，Java 版在我们的机器上约 1.7 秒（各次运行会有出入）。把总线的工人数调大再试一次（`BUS_WORKERS=10`），同样 6 单只要约 450 毫秒，排队数降到 1。总线的容量，直接决定了全公司系统之间能有多少吞吐。

总线控制台里，每一次调用都有记录（这就是「集中监控」的好处）：

```
[bus] inventory.getProduct   JSON→XML   200 204ms
[bus] inventory.reserve      JSON→XML   200 206ms
```

## 总线的接口

| 接口 | 作用 |
| --- | --- |
| `POST /bus/call/{service}` | 调用总线上的服务，请求和响应都是 JSON |
| `GET /bus/routes` | 查看路由表和端点表 |
| `PUT /bus/endpoints/{system}` | 运行时修改某个系统的地址，如 `{"url": "http://new-host:8082/erp"}` |
| `GET /bus/messages?limit=10` | 最近的调用日志 |
| `GET /bus/stats` | 工人数、最大排队数、调用总数 |
| `POST /bus/admin/power?up=false` | 模拟总线宕机 |
| `POST /bus/admin/reset` | 恢复默认路由、清空日志 |

## 目录结构

```
soa-esb/
├── scripts/demo.py
├── java/src/main/java/com/example/soa/
│   ├── SoaApplication.java        # 一个 jar，ROLE 决定扮演谁（@Profile）
│   ├── erp/ErpController.java     # ERP：只懂 XML
│   ├── bus/BusController.java     # 总线：路由表、JSON⇄XML、日志、限流
│   ├── order/OrderController.java # 订单：只懂 JSON，失败时补偿
│   └── xml/XmlMessages.java       # 最简单的 XML ⇄ Map 转换
└── python/soa/
    ├── erp_service.py
    ├── bus.py
    ├── order_service.py
    └── xmlmsg.py
```

这里的总线只有两百行，是为了让你看清 ESB 的四件事。真实的 ESB 产品（Apache Camel、MuleSoft、WSO2、IBM App Connect 等）还提供可视化编排、几十种协议连接器、消息持久化、事务、监控大盘，正文会介绍。
