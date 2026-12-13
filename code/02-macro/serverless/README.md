# Serverless 范例：把下单、发短信、日报写成三个函数，用本地运行器模拟函数平台（Java + Python）

对应正文：[第 2 章 2.9 Serverless](../../../chapters/02-macro/09-serverless.md)

```
            HTTP 触发（API 网关）            队列触发（SQS，一批最多 10 条）        定时触发（每天 0 点）
  POST /orders ──→ ┌─────────────┐  发消息  ┌──────────────┐               ┌─────────────┐
                   │ createOrder │ ──────→ │ sendOrderSms │               │ dailyReport │
                   │   512 MB    │  队列    │   128 MB     │               │   256 MB    │
                   └──────┬──────┘         └──────────────┘               └──────┬──────┘
                          │ 写                                                   │ 读
                          ▼                                                      ▼
                   ┌──────────────────────── 托管存储（表）────────────────────────┐
                   │  函数自己不存状态：实例随时会被回收，要留下来的东西都放在函数外面      │
                   └────────────────────────────────────────────────────────────┘
```

这个范例有两层：

1. **函数本身**：业务代码，写法和真实云函数一样。
   - Python：标准的 AWS Lambda handler，`def handler(event, context)`（阿里云函数计算也是这个签名）。
   - Java：**Spring Cloud Function**，每个函数就是一个 `java.util.function.Function` Bean，不依赖任何云厂商的类。
2. **本地运行器**：模拟函数平台替你做的事，让你在本机就能看到 Serverless 的「脾气」：
   - **实例池**：一个实例同一时刻只处理一个请求，并发高了平台自动开新实例
   - **冷启动**：新开实例要先初始化。Python 真的重新加载一遍模块；Java 真的新建一个 Spring 容器
   - **热启动**：复用已有实例，实例里的变量还在
   - **空闲回收**：太久没请求，实例被回收，缩容到 0（用虚拟时钟快进，不用真等）
   - **三种触发器**：HTTP、队列（批量 + 部分失败重试 + 死信）、定时
   - **计费**：按「内存 GB × 执行秒数」和请求次数算钱，并和常驻服务器对比

> 价格只是示意，参考 AWS Lambda 公开价格的量级：每百万次请求 0.20 美元，每 GB·秒约 0.0000167 美元，
> 每月免费 100 万次请求和 40 万 GB·秒；常驻服务器按每台每月 35 美元、两台高可用估算。**真实价格以云厂商官网为准。**

本节不需要任何中间件和 Docker：「托管表」用 `data/*.json` 文件模拟，「队列」在运行器的内存里。

## 目录

```
serverless/
├── python/
│   ├── functions/create_order.py     # 函数一：HTTP 触发
│   ├── functions/send_order_sms.py   # 函数二：队列触发，返回 batchItemFailures
│   ├── functions/daily_report.py     # 函数三：定时触发
│   ├── cloud.py                      # 模拟托管服务：表 + 队列
│   └── local_runner.py               # 本地函数平台：demo / serve / bill
└── java/
    ├── pom.xml                       # Spring Boot 3.5 + Spring Cloud Function
    └── src/main/java/com/example/serverless/
        ├── OrderFunctions.java       # 三个函数（Function Bean）
        ├── SlowClient.java           # 模拟冷启动时的耗时初始化
        ├── Cloud.java                # 模拟托管服务：表 + 队列
        ├── FunctionsApplication.java # 函数应用（由运行器在冷启动时启动）
        └── LocalRuntime.java         # 本地函数平台：demo / serve / bill
```

## 运行

```bash
# Python（3.12，只用标准库，不用装任何依赖）
cd python
python local_runner.py demo
python local_runner.py serve --port 8080
python local_runner.py bill --requests 10000000 --avg-ms 120 --memory 512

# Java（JDK 17+，Maven 3.9+）
cd java
mvn -q package -DskipTests
java -jar target/serverless-demo-1.0.0.jar demo
java -jar target/serverless-demo-1.0.0.jar serve --port 8080
java -jar target/serverless-demo-1.0.0.jar bill --requests 10000000 --avg-ms 120 --memory 512
```

如果 Java 输出的中文是乱码（比如在 Windows 命令行里），加上 `-Dstdout.encoding=UTF-8`。
环境变量：`DATA_DIR` 指定「托管表」的文件放在哪（默认 `data/`），`SIMULATED_INIT_MS` 指定模拟的初始化耗时（默认 400 毫秒）。

`serve` 模式下可以用 curl 玩：

```bash
curl -i -X POST localhost:8080/orders -H 'Content-Type: application/json' \
     -d '{"productId":1,"quantity":2,"phone":"13800000009"}'     # 看响应头 X-Cold-Start
curl -X POST localhost:8080/report                               # 手动触发日报
curl -X POST localhost:8080/admin/fast-forward -d '{"minutes":20}' # 快进 20 分钟，实例会被回收
curl localhost:8080/stats                                        # 调用次数、冷启动次数、GB·秒、实例数
```

## 实测输出

### Python 版

```
=== 1. 第一个请求：冷启动 ===
  REPORT createOrder  实例#1  冷启动 Init 405 ms    Duration   23.1 ms  Billed 24 ms  Memory 512 MB
  订单 ORD-547824，落在实例#1，是这个实例处理的第 1 个请求

=== 2. 接着来 4 个请求：热启动，复用同一个实例，模块级变量还在 ===
  REPORT createOrder  实例#1  热启动                Duration   20.5 ms  Billed 21 ms  Memory 512 MB
  ……（共 4 行）
  最后一个订单落在实例#1，这个实例已经处理了 5 个请求

=== 3. 突然来了 6 个并发请求：一个实例忙不过来，平台自动扩容（新实例都要冷启动）===
  REPORT createOrder  实例#1  热启动                Duration   25.9 ms  Billed 26 ms  Memory 512 MB
  REPORT createOrder  实例#4  冷启动 Init 401 ms    Duration   25.8 ms  Billed 26 ms  Memory 512 MB
  ……（实例#2 到 #6 都是冷启动）
  6 个请求分布在实例 [1, 2, 3, 4, 5, 6]，当前一共 6 个实例

=== 4. 快进 20 分钟，没有任何请求：实例被回收，缩容到 0 ===
    （平台回收了 createOrder 的实例 #1：空闲超过 15 分钟）
    ……（6 个实例全部回收）
  REPORT createOrder  实例#7  冷启动 Init 400 ms    Duration   22.3 ms  Billed 23 ms  Memory 512 MB
  订单 ORD-16A560：又是冷启动，新实例#7 的计数从头开始：第 1 个请求

=== 5. 队列触发：12 条短信消息，每批最多 10 条交给函数，其中 1 条手机号不对 ===
    [短信] ✓ 给 138****0001 发送：订单 ORD-547824 已下单，共 399 元
    ……（第一批 10 条全部成功）
  REPORT sendOrderSms 实例#8  冷启动 Init 1 ms      Duration  511.6 ms  Billed 512 ms  Memory 128 MB
    [短信] ✓ 给 139****0004 发送：订单 ORD-66D82D 已下单，共 1299 元
    [短信] ✗ ORD-16A560 手机号 'abc' 不对，标记为失败
  REPORT sendOrderSms 实例#8  热启动                Duration   50.2 ms  Billed 51 ms  Memory 128 MB
    （第 2 轮：2 条里 1 条失败，只把这 1 条放回队列重试）
    [短信] ✗ ORD-16A560 手机号 'abc' 不对，标记为失败
  REPORT sendOrderSms 实例#8  热启动                Duration    0.0 ms  Billed 1 ms  Memory 128 MB
    （重试 3 轮还失败，1 条消息进入死信队列，等人工处理）

=== 6. 定时触发：每天 0 点的销售日报 ===
    [日报] {'time': '...', 'orders': 12, 'revenue': 9507, 'topProduct': {'name': '显示器', 'quantity': 6}}
  REPORT dailyReport  实例#9  冷启动 Init 1 ms      Duration    0.1 ms  Billed 1 ms  Memory 256 MB

=== 7. 账单 ===
  本次演示：调用 16 次，冷启动 9 次，共 0.226 GB·秒，按示意价格约 $0.000007
  换算成一个月（每次 120 ms、512 MB，价格为示意，以官网为准）：
  每月       100,000 次 × 120 ms × 512 MB：函数约 $     0.00，2 台常驻服务器约 $70.00  → 函数更省
  每月    10,000,000 次 × 120 ms × 512 MB：函数约 $     5.13，2 台常驻服务器约 $70.00  → 函数更省
  每月   100,000,000 次 × 120 ms × 512 MB：函数约 $   113.13，2 台常驻服务器约 $70.00  → 服务器更省
  每月   300,000,000 次 × 120 ms × 512 MB：函数约 $   353.13，2 台常驻服务器约 $70.00  → 服务器更省
```

### Java 版（只列和 Python 版不同的地方）

```
=== 1. 第一个请求：冷启动（真的启动一个 Spring 容器）===
  REPORT createOrder  实例#1  冷启动 Init 4089 ms   Duration   74.6 ms  Billed 75 ms  Memory 512 MB

=== 3. 突然来了 6 个并发请求：一个实例忙不过来，平台自动扩容（新实例都要冷启动）===
  REPORT createOrder  实例#4  冷启动 Init 1591 ms   Duration   45.2 ms  Billed 46 ms  Memory 512 MB
  ……
=== 4. 快进 20 分钟 ===
  REPORT createOrder  实例#7  冷启动 Init 809 ms    Duration   52.9 ms  Billed 53 ms  Memory 512 MB
=== 5. 队列触发 ===
  REPORT sendOrderSms 实例#8  冷启动 Init 450 ms    Duration  522.8 ms  Billed 523 ms  Memory 128 MB
=== 6. 定时触发 ===
  REPORT dailyReport  实例#9  冷启动 Init 285 ms    Duration   17.1 ms  Billed 18 ms  Memory 256 MB
```

（测试机器负载较高，绝对数字偏大，看量级和对比就好。）

## 从输出里能看出什么

1. **冷启动是真实存在的代价**。Python 函数的冷启动主要是它自己的初始化（这里故意睡了 400 毫秒）；
   Java 函数第一次要启动整个 Spring 容器，要几秒。同一个 JVM 里后面的冷启动快一些（类已经加载过了），
   但在真实平台上，每个新实例都是一个全新的 JVM，每次都像第一次那么慢。
   这就是为什么 Java 上 Lambda 要配 SnapStart、GraalVM 原生镜像这些优化。
2. **初始化越少，冷启动越快**。`sendOrderSms` 和 `dailyReport` 没有耗时的初始化，Python 版冷启动只要 1 毫秒。
3. **实例里的状态靠不住**。热启动时 `invocationsInThisInstance` 一直在涨，换了实例、或者实例被回收，它就从 1 重新开始。
   订单必须存到「托管表」里，不能存在函数的变量里。
4. **并发 = 实例数**。6 个请求同时到，平台就开到 6 个实例。你不用管扩容，但每个新实例都要冷启动一次。
5. **队列批处理要报告部分失败**。12 条短信里只有 1 条有问题，只有这 1 条被重试，其余 11 个用户不会收到重复短信。
   重试几次还不行就进死信队列。
6. **钱是按用量算的**。每月十万次请求几乎免费；但请求量大到每月一亿次时，常驻服务器反而更便宜。
   **Serverless 省钱的前提是流量小或者忽高忽低**，不是在任何规模下都更便宜。

## 部署到真实平台时怎么配（示意）

本仓库没有真的部署到云上。真实部署时，`cloud.py` / `Cloud.java` 要换成云厂商的 SDK（比如 DynamoDB、SQS），
然后用一份配置描述「哪个函数、多少内存、什么触发器」。以 AWS SAM 为例，大致长这样：

```yaml
# template.yaml（示意）
Transform: AWS::Serverless-2016-10-31
Resources:
  CreateOrderFunction:
    Type: AWS::Serverless::Function
    Properties:
      Runtime: python3.12
      Handler: functions.create_order.handler
      MemorySize: 512
      Events:
        Api: { Type: HttpApi, Properties: { Path: /orders, Method: post } }
  SendOrderSmsFunction:
    Type: AWS::Serverless::Function
    Properties:
      Runtime: python3.12
      Handler: functions.send_order_sms.handler
      MemorySize: 128
      Events:
        Queue:
          Type: SQS
          Properties: { Queue: !GetAtt SmsQueue.Arn, BatchSize: 10, FunctionResponseTypes: [ReportBatchItemFailures] }
  DailyReportFunction:
    Type: AWS::Serverless::Function
    Properties:
      Runtime: python3.12
      Handler: functions.daily_report.handler
      MemorySize: 256
      Events:
        Daily: { Type: ScheduleV2, Properties: { ScheduleExpression: "cron(0 0 * * ? *)" } }
  SmsQueue:
    Type: AWS::SQS::Queue
```

Java 版部署到 AWS Lambda：加依赖 `spring-cloud-function-adapter-aws`，Handler 配成
`org.springframework.cloud.function.adapter.aws.FunctionInvoker::handleRequest`，
再用环境变量 `SPRING_CLOUD_FUNCTION_DEFINITION=createOrder` 指定函数。`OrderFunctions.java` 不用改。

阿里云函数计算的写法类似，在控制台或 Serverless Devs 的 `s.yaml` 里配置函数和触发器。
想在自己的 Kubernetes 上跑「缩容到 0」的服务，可以看 **Knative Serving**：它跑的是普通容器，按请求自动扩缩容。
