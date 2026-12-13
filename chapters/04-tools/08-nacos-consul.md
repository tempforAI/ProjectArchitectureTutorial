# 4.8 注册中心与配置中心：Nacos、Consul

> 📺 配套视频：[videos/ch04-08-nacos-consul.mp4](../../videos/ch04-08-nacos-consul.mp4) ｜ 💻 代码：[code/04-tools/registry-config](../../code/04-tools/registry-config/)

学完这一节，你应该能回答：

1. 服务多了以后，「服务 A 怎么找到服务 B」为什么会成为问题？
2. 注册中心是怎么工作的？注册、心跳、健康检查、发现分别是什么？
3. 配置中心解决什么问题？「改配置不用重启」是怎么做到的？
4. 为什么常说「注册中心要选 AP」？CAP 在这里到底怎么用？
5. **Nacos、Consul、Eureka、ZooKeeper、etcd、Apollo 怎么选？什么时候根本不需要它们？**

---

## 4.8.1 一句话认识：连锁餐厅的「总部通讯录」和「总部公告栏」

你的餐厅已经开成了**连锁店**：城里有十几家分店，还有中央厨房、配送中心、采购部。问题来了：

- 配送中心要给「中央厨房」送货，中央厨房今天在城东开了一个新厨房，城西那个在装修暂停营业。配送员怎么知道该去哪？
- 总部决定「今天全场八折」。怎么让十几家分店同时知道，而不是挨个打电话？

于是总部建了两样东西：

| 连锁餐厅 | 它干什么 | 对应软件里的 |
| --- | --- | --- |
| **总部通讯录** | 每家店开业时来登记地址电话，关门时来注销；总部每隔几分钟打电话问一句「还在营业吗」，没人接就标记为「暂停」。谁要找中央厨房，先查通讯录，只会查到正在营业的那几家 | **注册中心**（服务注册与发现） |
| **总部公告栏** | 打折活动、营业时间、菜价都贴在这里。分店不用每天打电话问，公告一换，所有分店的电子屏马上跟着变 | **配置中心**（统一配置、动态刷新） |

对应到软件里：

- **注册中心**：服务启动时把「我是谁、我在哪个 IP 和端口」登记上去；别的服务要调用它，先问注册中心要一份**当前健康的实例名单**，再从里面挑一个。
- **配置中心**：所有服务的配置（开关、阈值、文案、数据库地址）集中放在一个地方。改了以后，正在运行的服务**几秒内就拿到新值**，不用重新发布、不用重启。

很多产品两样都能做，比如 **Nacos** 和 **Consul**，所以本节把它们放在一起讲。

---

## 4.8.2 没有注册中心的时候：写死地址的痛

上一节的网关例子里，我们把商品服务的地址写死在了配置里：

```yaml
product-service:
  - uri: http://product-1:9000
  - uri: http://product-2:9000
```

两个实例的时候还好。想象一下真实的电商系统：

- 订单服务调库存服务、优惠券服务、用户服务、支付服务；支付服务又调风控服务、账户服务……几十个服务互相调用。
- 每个服务有 3 到 50 个实例。双十一前要临时扩容，库存服务从 5 台加到 30 台。
- 在 Kubernetes 或云上，实例的 IP 是**随时会变**的：重启一次、迁移一次，IP 就换了。
- 某台机器半夜内存坏了，进程还在，但每个请求都超时。

如果地址写死在配置里：

| 场景 | 写死地址的后果 |
| --- | --- |
| 扩容加了 25 台 | 所有调用库存服务的服务都要改配置、重新发布 |
| 一台机器挂了 | 调用方还在往它那里发请求，直到有人手动把它从配置里删掉 |
| 实例 IP 变了 | 调用失败，直到有人改配置 |
| 发布新版本（滚动重启） | 每重启一台，就有一段时间请求打到正在重启的实例上 |

问题的根源是：**「谁在哪里、谁还活着」这个信息是动态的，却被写在了静态的配置里。** 注册中心就是把这份信息变成动态的。

---

## 4.8.3 注册中心怎么工作

### 五个动作

```mermaid
sequenceDiagram
    participant I as 库存服务实例
    participant R as 注册中心
    participant O as 订单服务（调用方）
    I->>R: ① 注册：我是 inventory-service，地址 10.0.0.5:8080
    loop 每隔几秒
        R->>I: ② 健康检查：你还好吗？（或者实例主动发心跳）
        I-->>R: 我很好（200）
    end
    O->>R: ③ 发现：inventory-service 有哪些健康实例？
    R-->>O: [10.0.0.5:8080, 10.0.0.6:8080, ...]
    R-->>O: ④ 订阅推送：名单变了，这是新名单
    O->>I: 挑一个实例直接调用（客户端负载均衡）
    I->>R: ⑤ 注销：我要下线了
```

| 动作 | 意思 | 本节代码里 |
| --- | --- | --- |
| **① 注册** | 实例启动时登记：服务名、IP、端口、元数据（版本、机房、语言等标签） | Java 引入依赖自动完成；Python 调 `PUT /v1/agent/service/register` |
| **② 健康检查** | 确认实例还活着，不健康的从名单里摘掉 | Consul 每 5 秒访问一次 `/actuator/health`（Java）或 `/health`（Python） |
| **③ 发现** | 调用方按服务名查询健康实例列表 | `DiscoveryClient.getInstances()`；`GET /v1/health/service/<名字>?passing=true` |
| **④ 订阅 / 缓存** | 调用方在本地缓存名单，名单变化时更新，不用每次调用都去问注册中心 | Spring Cloud LoadBalancer 的实例缓存 |
| **⑤ 注销** | 实例正常关闭时主动下线，调用方马上就不会再调它 | Spring 关闭时自动注销；Python 在 `lifespan` 结束时注销 |

注意第 ④ 步：**调用方不会每次调用都去问注册中心**，而是在本地缓存一份名单。这有两个好处：快（不多一次网络请求）；稳（注册中心短暂挂了，调用方还能用缓存的名单继续工作）。代价是名单有几秒的延迟，所以调用方还需要配合**超时和重试**，万一打到了刚挂的实例，能快速换一个。

### 健康检查的两种方式

| 方式 | 怎么做 | 比喻 | 谁在用 |
| --- | --- | --- | --- |
| **客户端心跳** | 实例每隔几秒主动给注册中心发一条「我还活着」，一段时间没收到就判定挂了 | 分店每小时给总部发一条短信报平安 | Eureka、Nacos 的临时实例 |
| **服务端探测** | 注册中心主动去访问实例的健康接口（HTTP、TCP、执行脚本） | 总部每小时打电话过去问 | Consul、Nacos 的持久实例、Kubernetes 探针 |

心跳只能证明「进程还在」；服务端探测访问的是真实的健康接口，能发现「进程在、但数据库连不上了」这种半死不活的状态。本节代码里，我们故意把 `/actuator/health` 弄成返回 503，Consul 几秒内就把这个实例从健康名单里摘掉了，而它的进程其实还活着。

### 客户端发现 vs 服务端发现

拿到实例名单之后，谁来挑选「这次调用哪一个」？

| | 客户端发现 | 服务端发现 |
| --- | --- | --- |
| 做法 | 调用方自己从注册中心拿名单，自己做负载均衡 | 调用方只认一个固定地址，由中间的负载均衡器去查名单、转发 |
| 例子 | Spring Cloud LoadBalancer、Dubbo、本节代码 | Kubernetes Service、云负载均衡器、4.7 节的网关 |
| 优点 | 少一跳网络，调用方可以按自己的策略挑（就近、按版本） | 调用方什么都不用知道，和语言无关 |
| 缺点 | 每种语言都要有客户端库 | 多一跳；中间的负载均衡器要高可用 |

Java 的 Spring Cloud 体系是典型的**客户端发现**。到了 Kubernetes 里，更常见的是**服务端发现**：你调用 `http://inventory-service`，Kubernetes 的 Service 帮你转发到某个 Pod（4.9 节会讲）。

---

## 4.8.4 配置中心：改配置不用重启

### 没有配置中心的时候

配置一般写在 `application.yml`、`.env` 文件或环境变量里，跟着程序一起打包、一起发布。这在服务少的时候没问题，但慢慢会遇到这些麻烦：

| 麻烦 | 例子 |
| --- | --- |
| **改一个开关要重新发布** | 秒杀活动要在晚上 8 点准时打开，难道 8 点整去发版？ |
| **几十个实例的配置不一致** | 改配置时漏了几台机器，同一个用户刷新一下页面看到两种价格 |
| **多环境管理混乱** | 开发、测试、预发、生产四套配置，靠复制文件，改了一套忘了另一套 |
| **敏感信息散落各处** | 数据库密码写在代码仓库里，谁都能看到 |
| **改错了没法快速回滚** | 不知道谁在什么时候改了什么 |

### 配置中心提供什么

- **集中管理**：所有服务、所有环境的配置放在一个地方，按「服务名 + 环境」组织。
- **动态刷新**：改了以后推送给正在运行的实例，几秒内生效，不用重启。
- **版本和审计**：每次修改都有记录，一键回滚到上一版。
- **灰度发布配置**：新配置先推给一两台实例试试，没问题再全量。
- **权限**：生产环境的配置只有少数人能改。

### 「不用重启」是怎么做到的：推、拉、长轮询

服务怎么知道配置变了？三种方式：

| 方式 | 做法 | 优缺点 |
| --- | --- | --- |
| **定时拉（轮询）** | 服务每隔 N 秒问一次「配置变了吗」 | 简单；但间隔短了浪费，间隔长了慢 |
| **推** | 配置中心主动通知服务 | 实时；但配置中心要维护和所有实例的长连接 |
| **长轮询 / 阻塞查询** | 服务发一个请求问「版本号 5 之后变了吗」，配置中心**不马上回答**，挂着等，直到配置变了或者等满 30 秒才返回 | 接近实时，又不用维护复杂的推送通道。**Nacos、Apollo、Consul 都用这个思路** |

本节代码正好两种都有：

- Java 版的 Spring Cloud Consul 每 1 秒检查一次（定时拉），所以大约 1 到 2 秒生效。
- Python 版用 Consul 的**阻塞查询**：`GET /v1/kv/<key>?index=上次的版本号&wait=30s`，配置一变请求立刻返回，0.1 秒左右就生效。

拿到新配置之后，程序内部还要「换上」它。Spring 的做法是发布一个刷新事件，重新绑定所有 `@ConfigurationProperties` 对象，以及重建 `@RefreshScope` 标记的 Bean。

> **注意：不是所有配置都适合动态刷新。** 业务开关、阈值、文案、限流参数非常适合；但数据库连接池大小、端口号、线程池这类「启动时就定下来」的配置，动态改了往往不生效，或者需要特殊处理。改这类配置，老老实实滚动重启。

---

## 4.8.5 CAP：为什么常说「注册中心要选 AP」

挑注册中心时，你一定会看到「ZooKeeper 是 CP，Eureka 是 AP」这种说法。先用大白话解释一下 **CAP**。

一个分布式系统（多台机器一起工作），在**网络出问题、机器之间断联**（叫「分区」，P）的时候，只能在两者里选一个：

- **C（一致性）**：宁可不回答，也不给你过时的数据。
- **A（可用性）**：一定给你一个回答，哪怕可能是旧的。

比喻：总部通讯录在三个城市各有一个副本。某天城市之间的电话线断了：

- **选 C**：北京的副本说「我没法确认上海那边有没有更新，所以我暂停查询」。查通讯录的人只能干等。
- **选 A**：北京的副本说「这是我手上的名单，可能不是最新的，你先用着」。

**对注册中心来说，A 通常更重要。** 为什么？

- 拿到一份「几秒前的名单」，最坏情况是调到一个刚挂的实例，调用失败，重试一次换一个就好。
- 拿不到名单，所有服务之间的调用全部中断，整个系统停摆。

所以：

| 注册中心 | 一致性模型 | 说明 |
| --- | --- | --- |
| **Eureka** | AP | 每个节点都能独立提供服务；还有「自我保护」：短时间内大量实例心跳丢失时，宁可保留它们，也不批量剔除（怀疑是网络问题而不是实例真挂了） |
| **Nacos** | 临时实例 AP，持久实例 CP | 默认是临时实例（AP，基于自研的 Distro 协议），配置数据用 CP（Raft 协议） |
| **Consul** | CP（Raft） | server 节点超过半数存活才能写入；读可以选择「stale」模式放宽一致性换取可用性 |
| **ZooKeeper** | CP（ZAB） | 选主期间（几秒到几十秒）整个集群不可用 |
| **etcd** | CP（Raft） | Kubernetes 的大脑，存所有集群状态 |

**但配置中心更偏向 C**：配置改了，你希望所有实例尽快拿到同一份，不能这台是新开关、那台是旧开关太久。好在配置读多写少，而且服务启动后会把配置缓存在本地（Nacos、Apollo 还会存一份到本地磁盘），配置中心短暂不可用也不影响运行。

> 实际选型时，CP 还是 AP 不是决定性因素。Consul 是 CP，照样被大量公司当注册中心用，因为客户端有缓存，集群也部署成 3 或 5 个节点，真正整个不可用的时间很少。更重要的是团队技术栈、运维能力和生态。

---

## 4.8.6 完整例子：库存服务的注册、发现和动态配置

代码在 [code/04-tools/registry-config](../../code/04-tools/registry-config/)，`docker compose up --build` 一条命令启动。

### 第 0 步：需求

电商系统的**库存服务**：

1. 部署多个实例，订单服务按服务名调用它，**不写任何 IP**。
2. 某个实例出了故障（比如连不上数据库），要**自动从可用名单里摘掉**，恢复后自动加回来。
3. 运营要能随时修改三项配置，**不重启服务**：库存紧张的阈值、秒杀开关、活动文案。

### 第 1 步：选型

团队里既有 Java 也有 Python；Kubernetes 还没上；希望注册中心和配置中心一个组件搞定，并且有现成的网页控制台。候选：Nacos 和 Consul。

- **Nacos**：Spring Cloud Alibaba 生态，中文文档好，配置中心功能更强（命名空间、分组、灰度、历史版本）。Python 也有官方 SDK。
- **Consul**：单个 Go 程序，镜像只有几十 MB，启动只要几秒；HTTP API 非常简单，任何语言用几行代码就能接入；自带健康检查和 KV 存储。

这个例子选 Consul：它轻，读者用笔记本就能跑起来，而且 HTTP API 简单到可以不用任何客户端库，方便你看清底层原理。4.8.7 节给出换成 Nacos 的写法。

架构：

```
                      ┌──────────────── Consul ────────────────┐
                      │ 服务目录：inventory-service × 4 个实例  │
                      │ KV 存储：config/inventory-service/data │
                      └──────────────▲──────────▲─────────────┘
              ① 注册 / ② 被体检       │          │ ③ 查健康实例 / ④ 监听配置
       ┌──────────────┬──────────────┼──────────┼──────────────┐
  java-inventory-1  java-inventory-2  python-inventory-1  python-inventory-2
       （每个实例既能被调用，也能用服务名去调用别的实例）
```

注意：**Java 实例和 Python 实例注册在同一个服务名下**。注册中心只认「服务名 + 地址 + 端口 + 健康状态」，不在乎你是什么语言写的。

### 第 2 步：Java 版，几乎零代码

Spring Cloud 把注册中心抽象成了统一的接口，接入 Consul 只需要加依赖、写配置：

```xml
<dependency>   <!-- 注册与发现 -->
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-consul-discovery</artifactId>
</dependency>
<dependency>   <!-- 配置中心 -->
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-consul-config</artifactId>
</dependency>
```

[application.yml](../../code/04-tools/registry-config/java/src/main/resources/application.yml)：

```yaml
spring:
  application:
    name: inventory-service           # 服务名：别人用它找到你，也决定读哪份远程配置
  config:
    import: "optional:consul:"        # 启动时从 Consul 读配置；连不上就用本地默认值
  cloud:
    consul:
      host: ${CONSUL_HOST:localhost}
      port: 8500
      config:
        format: YAML
        prefixes: config              # 读 config/inventory-service/data
        data-key: data
        watch:
          delay: 1000                 # 每秒检查一次配置有没有变
      discovery:
        instance-id: ${INSTANCE_ID:inventory-java-${server.port}}   # 必须唯一
        hostname: ${SERVICE_HOST:localhost}       # 告诉别人怎么找到我
        metadata:
          lang: java
        health-check-path: /actuator/health
        health-check-interval: 5s                 # Consul 每 5 秒体检一次
        health-check-critical-timeout: 30s        # 连续不健康 30 秒就注销
        query-passing: true                       # 查询时只要健康实例（默认是 false！）
    loadbalancer:
      cache:
        ttl: 2s                                   # 实例名单在本地缓存 2 秒（默认 35 秒）
```

几个值得注意的配置：

- `query-passing: true`：默认是 `false`，也就是说**不健康的实例也会被返回**，负载均衡器照样会把请求发过去。这是一个很常见的坑。
- `health-check-critical-timeout`：实例硬崩溃（来不及主动注销）时，靠它最终把「僵尸实例」清掉。
- `hostname`：实例要告诉注册中心「别人怎么访问我」。在容器里，程序自己看到的 IP 往往不是别人能访问的地址，需要显式指定。

**用服务名调用**，只要给 `RestClient` 加一个 `@LoadBalanced`：

```java
@Bean
@LoadBalanced                      // 让 URL 里的服务名被替换成真实的「IP:端口」
public RestClient.Builder loadBalancedRestClientBuilder() {
    return RestClient.builder();
}

// 调用：URL 里写的是服务名，不是 IP
Map<String, Object> resp = lbClient.get()
        .uri("http://inventory-service/stock/{sku}", sku)
        .retrieve()
        .body(Map.class);
```

**动态配置**，用一个普通的 `@ConfigurationProperties` 类就行：

```java
@ConfigurationProperties(prefix = "inventory")
public class InventoryProperties {
    private int lowStockThreshold = 10;        // 本地默认值
    private boolean flashSaleEnabled = false;
    private String banner = "日常价";
    // getter / setter ...
}
```

配置变化时，Spring Cloud 会重新绑定这个对象，业务代码下一次读 `props.isFlashSaleEnabled()` 就是新值。注意它必须有 setter，不能写成 Java 的 `record`。

**健康检查**，写一个 `HealthIndicator`，它的结果会汇总进 `/actuator/health`：

```java
@Component("demoSwitch")
public class HealthSwitch implements HealthIndicator {
    private final AtomicBoolean healthy = new AtomicBoolean(true);
    public void set(boolean up) { healthy.set(up); }
    @Override
    public Health health() {
        return healthy.get() ? Health.up().build() : Health.down().build();   // DOWN → HTTP 503
    }
}
```

这个开关只是为了演示。真实项目里不用自己写，Spring Boot 已经内置了数据库、Redis、磁盘空间等检查项：数据库连不上，`/actuator/health` 自动变成 DOWN，注册中心自动摘掉这个实例。

### 第 3 步：Python 版，直接调 HTTP API

Python 版没用第三方 Consul 库，只用了 4 个 HTTP 接口，[consul_client.py](../../code/04-tools/registry-config/python/app/consul_client.py)：

```python
# 注册：带上健康检查的配置，让 Consul 定期来体检
async def register(self, service, instance_id, host, port, health_path, meta):
    body = {"ID": instance_id, "Name": service, "Address": host, "Port": port, "Meta": meta,
            "Check": {"HTTP": f"http://{host}:{port}{health_path}",
                      "Interval": "5s", "Timeout": "2s",
                      "DeregisterCriticalServiceAfter": "30s"}}
    await self.http.put("/v1/agent/service/register", json=body)

# 发现：只要健康的实例
async def healthy_instances(self, service):
    resp = await self.http.get(f"/v1/health/service/{service}", params={"passing": "true"})
    return [{"id": e["Service"]["ID"], "host": e["Service"]["Address"], "port": e["Service"]["Port"]}
            for e in resp.json()]

# 读配置：index > 0 时是阻塞查询，值没变就挂着等，变了立刻返回
async def get_kv(self, key, index=0, wait="30s"):
    params = {"index": index, "wait": wait} if index else {}
    resp = await self.http.get(f"/v1/kv/{key}", params=params)
    new_index = int(resp.headers.get("X-Consul-Index", "0"))
    ...
```

监听配置的后台任务，[main.py](../../code/04-tools/registry-config/python/app/main.py)：

```python
async def watch_config():
    index = 0
    while True:
        text, new_index = await consul.get_kv(CONFIG_KEY, index=index)   # 没变化时挂在这里最多 30 秒
        if new_index != index:
            apply_config(text)                                            # 变了：换上新配置
        index = new_index if new_index >= index else 0
```

`apply_config` 里有一个小细节：它**整体替换**成一个新字典（`config = new`），而不是逐个字段修改旧字典。这样正在处理的请求要么看到完整的旧配置，要么看到完整的新配置，不会看到「改了一半」的配置。

启动和关闭时注册、注销，用 FastAPI 的 `lifespan`：

```python
@asynccontextmanager
async def lifespan(app):
    text, _ = await consul.get_kv(CONFIG_KEY)           # 先同步读一次配置
    apply_config(text)
    await consul.register(SERVICE_NAME, INSTANCE_ID, SERVICE_HOST, SERVICE_PORT, "/health", {"lang": "python"})
    watcher = asyncio.create_task(watch_config())       # 再开始监听
    yield
    watcher.cancel()
    await consul.deregister(INSTANCE_ID)                # 关闭时主动注销
```

### 第 4 步：跑起来

```bash
docker compose up --build
python scripts/demo.py
```

实际输出（节选）：

```
======== 1) 服务发现：问注册中心，inventory-service 现在有哪些健康实例 ========
  inventory-java-18551     172.17.0.1:18551       语言=java
  inventory-java-18552     172.17.0.1:18552       语言=java
  inventory-python-18561   172.17.0.1:18561       语言=python
  inventory-python-18562   172.17.0.1:18562       语言=python

======== 2) 用服务名调用 8 次：负载均衡在所有健康实例之间轮流分 ========
   {'inventory-python-18561': 2, 'inventory-python-18562': 2, 'inventory-java-18551': 2, 'inventory-java-18552': 2}

======== 3) 健康检查：把 inventory-java-18551 弄成不健康，等 Consul 体检发现它 ========
  0.6 秒后，inventory-java-18551 从健康列表里消失了（Consul 每 5 秒体检一次）
   再调用 8 次： {'inventory-python-18562': 3, 'inventory-java-18552': 3, 'inventory-python-18561': 2}

======== 4) 配置中心：在 Consul 里打开秒杀开关，不重启任何服务 ========
  1.7 秒后生效： {'sku': 'sku-2', 'stock': 8, 'low_stock': False, 'flash_sale': True, 'banner': '双十一秒杀，全场五折', ...}
  其他实例也都拿到了新配置：
    inventory-python-18561   banner=双十一秒杀，全场五折
    inventory-java-18551     banner=双十一秒杀，全场五折
    ...
```

注意第 4 步的 `low_stock`：阈值从 10 改成了 5，库存 8 件就不再算「紧张」了。**同一份代码、同一个进程，行为随着配置中心的一次修改而改变**，这就是动态配置的威力，也是它的风险（见 4.8.10 节）。

再试两种下线方式，体会「主动注销」和「健康检查」的分工：

- `docker compose stop python-inventory-2`：程序收到关闭信号，主动注销，Consul 里**立刻**少一个。
- `docker compose kill java-inventory-2`：程序被直接杀死，来不及注销。Consul 要等下一次体检失败（最多 5 秒）才标记为不健康，30 秒后才把它注销。

---

## 4.8.7 换成 Nacos 怎么写

Nacos（读作「那扣斯」，Naming and Configuration Service）是阿里巴巴开源的注册中心 + 配置中心，在国内 Java 微服务里用得最多。

### Nacos 的几个概念

Nacos 用三层来组织配置，比 Consul 的「一个 key」更细：

| 概念 | 意思 | 常见用法 |
| --- | --- | --- |
| **命名空间（Namespace）** | 最大的隔离单位，不同命名空间的服务互相看不见 | 按环境分：dev、test、prod |
| **分组（Group）** | 命名空间下再分组 | 按项目或业务线分：mall、pay |
| **Data ID** | 一份配置文件的名字 | `inventory-service.yaml` |

服务注册也一样按命名空间和分组隔离，开发环境的订单服务不会调到生产环境的库存服务。

### 代码怎么改

业务代码（`InventoryController`、`InventoryProperties`）**一行都不用改**，只换依赖和配置。这就是 Spring Cloud 抽象层（`DiscoveryClient`、`@LoadBalanced`、`@ConfigurationProperties`）的价值。

依赖（Spring Boot 3.5 / Spring Cloud 2025.0 对应 Spring Cloud Alibaba 2025.0.x）：

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.alibaba.cloud</groupId>
            <artifactId>spring-cloud-alibaba-dependencies</artifactId>
            <version>2025.0.0.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependency>
    <groupId>com.alibaba.cloud</groupId>
    <artifactId>spring-cloud-starter-alibaba-nacos-discovery</artifactId>
</dependency>
<dependency>
    <groupId>com.alibaba.cloud</groupId>
    <artifactId>spring-cloud-starter-alibaba-nacos-config</artifactId>
</dependency>
```

配置：

```yaml
spring:
  application:
    name: inventory-service
  config:
    # 读 Nacos 里 Data ID = inventory-service.yaml、Group = DEFAULT_GROUP 的配置，refreshEnabled=true 表示动态刷新
    import: "optional:nacos:inventory-service.yaml?group=DEFAULT_GROUP&refreshEnabled=true"
  cloud:
    nacos:
      server-addr: ${NACOS_ADDR:localhost:8848}
      discovery:
        namespace: dev                 # 命名空间 id，不写就是 public
        group: DEFAULT_GROUP
        metadata:
          lang: java
      config:
        namespace: dev
        file-extension: yaml
```

启动一个单机版 Nacos 体验（Nacos 3.x 的控制台端口是 8080，注册和配置的接口端口是 8848）：

```bash
docker run -d --name nacos -e MODE=standalone \
  -e NACOS_AUTH_TOKEN=<一段至少 32 个字符的 Base64 字符串> \
  -e NACOS_AUTH_IDENTITY_KEY=demo -e NACOS_AUTH_IDENTITY_VALUE=demo \
  -p 8080:8080 -p 8848:8848 -p 9848:9848 nacos/nacos-server:v3.3.1
```

> Nacos 是 Java 程序，单机版也要 1GB 左右内存，比 Consul 重得多。Nacos 2.x 起客户端和服务端之间用 gRPC 长连接（9848 端口）推送变更，所以这个端口也要开放。

Python 接入 Nacos 可以用官方的 `nacos-sdk-python`，或者像我们的 Consul 版一样直接调它的 HTTP Open API。

### Nacos 和 Consul 的差别

| | Nacos | Consul |
| --- | --- | --- |
| 开发语言 | Java | Go |
| 资源占用 | 较重（单机 1GB 左右内存） | 很轻（几十 MB） |
| 注册中心一致性 | 临时实例 AP，持久实例 CP | CP（Raft） |
| 健康检查 | 临时实例靠客户端心跳；持久实例由服务端探测 | 服务端探测（HTTP、TCP、gRPC、脚本），或客户端上报 TTL |
| 配置中心 | 强：命名空间、分组、历史版本、回滚、灰度发布、监听查询 | 基础：KV 存储 + 阻塞查询，版本管理要自己做 |
| 生态 | Spring Cloud Alibaba、Dubbo，国内资料极多 | HashiCorp 生态（Vault、Nomad、Terraform）、服务网格（Consul Connect），海外更常见 |
| 多数据中心 | 支持一般 | 原生支持多数据中心 |
| 适合 | 国内 Java 团队，Spring Cloud Alibaba 技术栈 | 多语言团队、轻量部署、已经在用 HashiCorp 工具 |

---

## 4.8.8 同类工具怎么选

### 一张大表

| 工具 | 定位 | 一致性 | 优点 | 代价 | 适合 |
| --- | --- | --- | --- | --- | --- |
| **Nacos** | 注册中心 + 配置中心 | AP / CP 可选 | 二合一、控制台好用、配置功能强、中文资料多 | Java 程序较重；集群部署需要 MySQL | **国内 Java 微服务首选** |
| **Consul** | 注册中心 + KV 配置 + 服务网格 | CP | 轻量、多语言友好、健康检查强、多数据中心 | 配置管理功能比较基础 | 多语言、轻量、海外团队 |
| **Eureka** | 只做注册中心 | AP | Netflix 出品，Spring Cloud 早期标配，简单 | 2.x 已停止开发，1.x 只维护；没有配置中心 | 老项目，新项目不推荐 |
| **ZooKeeper** | 分布式协调（选主、分布式锁、元数据） | CP | 成熟稳定；Kafka（老版本）、Dubbo、HBase 都用它 | 当注册中心偏重；选主期间不可用；运维复杂 | Dubbo 老项目、需要分布式协调 |
| **etcd** | 分布式 KV 存储 | CP | Kubernetes 的核心存储；API 简洁、可靠 | 本身不带服务注册的上层功能 | Kubernetes 生态、自研平台 |
| **Apollo** | 只做配置中心 | - | 携程开源，配置管理最完善：灰度、权限、审计、多环境、多集群 | 部署组件多（Config、Admin、Portal 三个服务 + MySQL） | 配置管理要求很高的中大型公司 |
| **Spring Cloud Config** | 只做配置中心 | - | 配置放在 Git 仓库，天然有版本管理 | 动态刷新要配合消息总线（Spring Cloud Bus）；功能少 | 纯 Spring 小团队，能接受 Git 管理配置 |
| **Kubernetes 自带** | Service（发现）+ ConfigMap / Secret（配置） | CP（etcd） | 不用额外部署任何组件；和语言无关 | 配置热更新能力弱；没有配置中心的灰度、审计 | **已经在 Kubernetes 上的团队** |

### 怎么选

```mermaid
flowchart TD
    A[需要服务发现 / 集中配置] --> B{已经跑在 Kubernetes 上？}
    B -- 是 --> C{配置需要灰度、审计、<br/>运营频繁修改？}
    C -- 否 --> D[直接用 K8s Service + ConfigMap<br/>不额外引入组件]
    C -- 是 --> E[K8s Service 做发现<br/>+ Nacos / Apollo 做配置]
    B -- 否 --> F{主要技术栈？}
    F -- Java / Spring Cloud Alibaba --> G[Nacos<br/>注册 + 配置二合一]
    F -- 多语言 / 想要轻量 --> H[Consul]
    F -- Dubbo 老项目 --> I[ZooKeeper 或迁到 Nacos]
    G --> J{配置管理要求极高？<br/>多部门、严格权限审批}
    J -- 是 --> K[注册用 Nacos<br/>配置用 Apollo]
    J -- 否 --> L[Nacos 一个就够]
```

一句话版本：

- **国内、Java、Spring Cloud**：Nacos。
- **多语言、轻量、海外**：Consul。
- **已经在 Kubernetes 上**：先用 Kubernetes 自带的 Service 和 ConfigMap，不够再加。
- **配置管理要求极高**：配置中心单独用 Apollo。
- **新项目别选**：Eureka（停止开发）、拿 ZooKeeper 当注册中心。

---

## 4.8.9 什么时候该引入，什么时候别引入

### 该引入的信号

| 信号 | 例子 |
| --- | --- |
| **服务之间互相调用，实例数会变** | 微服务拆了 5 个以上，经常扩缩容 |
| **实例 IP 不固定** | 在云上弹性伸缩、容器漂移，IP 每次都不一样 |
| **改配置要发版，影响了业务** | 秒杀开关、限流阈值、活动文案，运营希望随时改 |
| **几十个实例的配置经常不一致** | 改配置靠登录每台机器，总有漏的 |
| **多环境配置管理混乱** | 开发、测试、生产配置靠复制文件 |

### 先别急着引入的情况

| 情况 | 为什么 | 怎么办 |
| --- | --- | --- |
| **单体应用** | 没有服务间调用，不需要发现；配置用文件 + 环境变量就够 | 配置文件 + 环境变量；敏感信息放云厂商的密钥管理服务 |
| **两三个服务，实例固定** | 多一个要高可用部署的组件，收益很小 | 用域名 + 负载均衡器（云 SLB 或 Nginx），写在配置里 |
| **已经在 Kubernetes 上** | K8s 的 Service 就是服务发现，ConfigMap 就是配置 | 先用 K8s 自带的，确实不够再引入 |
| **配置一年改不了几次** | 配置中心的动态刷新用不上 | 配置文件 + 发布流程 |
| **团队没人能维护** | 注册中心挂了，所有服务调用都可能受影响 | 用云厂商托管的版本（阿里云 MSE 提供托管的 Nacos、ZooKeeper） |

---

## 4.8.10 常见误区和坑

| 坑 | 表现 | 怎么避免 |
| --- | --- | --- |
| **查询时没过滤不健康实例** | 实例已经挂了，请求还是被发过去 | Spring Cloud Consul 要配 `query-passing: true`；直接调 API 时带 `passing=true` |
| **注册了错误的地址** | 在容器里注册的是容器内部 IP 或 `localhost`，别人访问不到 | 显式配置注册地址（`hostname`、`prefer-ip-address`、`ip`） |
| **实例 id 重复** | 两个实例用了同一个 id，后注册的覆盖了先注册的，名单里永远只有一个 | 实例 id 带上主机名或随机数，范例里用 `INSTANCE_ID` 环境变量区分 |
| **健康检查太敷衍** | `/health` 永远返回 200，数据库挂了也不会被摘掉 | 健康检查要检查关键依赖；但也别检查太多非关键依赖，否则一个下游抖动会让所有实例同时「不健康」 |
| **健康检查太敏感** | 一次超时就摘掉，网络抖一下全部下线 | 连续失败几次才判定不健康；Eureka 的「自我保护」就是为了防这个 |
| **关闭时不注销** | 发布时每重启一台，就有几秒请求打到已经关掉的实例 | 优雅停机：先注销、等几秒、再停止处理请求 |
| **注册中心只部署一台** | 它一挂，新实例注册不上，调用方的缓存过期后找不到任何实例 | 集群部署 3 或 5 个节点（奇数，方便选主） |
| **调用方没有本地缓存** | 每次调用都问注册中心，注册中心成了性能瓶颈和单点 | 用框架自带的缓存（Spring Cloud LoadBalancer、Nacos 客户端都有） |
| **在配置中心里随手改生产配置** | 一个手抖，所有实例几秒内同时生效，全站故障。**动态配置的威力和风险是一样大的** | 生产配置要审批；先灰度到一两台；保留历史版本，出问题一键回滚 |
| **数据库密码明文放配置中心** | 能看配置的人都能看到密码 | 用加密配置，或者专门的密钥管理（HashiCorp Vault、云厂商 KMS / Secrets Manager） |
| **所有配置都想动态刷新** | 改了连接池大小发现不生效，或者刷新时出现半新半旧的状态 | 只把业务开关、阈值、文案这类做成动态；基础设施类配置走重启 |

---

## 4.8.11 检查清单

**引入之前问自己**：

- [ ] 服务之间有调用吗？实例数和 IP 会经常变吗？
- [ ] 是不是已经在 Kubernetes 上了？K8s 自带的够不够？
- [ ] 哪些配置真的需要「不重启就生效」？
- [ ] 团队的技术栈是什么？（Java 选 Nacos，多语言选 Consul）
- [ ] 谁来维护？自建还是用云托管？

**上线之前检查**：

- [ ] 注册中心集群部署 3 或 5 个节点
- [ ] 注册的地址是别人能访问到的地址；实例 id 唯一
- [ ] 健康检查检查了关键依赖，并且连续失败几次才摘除
- [ ] 查询只返回健康实例
- [ ] 调用方有本地缓存，并配合超时和重试
- [ ] 应用关闭时主动注销（优雅停机）
- [ ] 配置中心有本地默认值兜底，连不上也能启动
- [ ] 生产配置修改有审批、有灰度、能回滚
- [ ] 密码、密钥不以明文放在配置中心

---

## 动手练习

1. **跑起来**：在 [code/04-tools/registry-config](../../code/04-tools/registry-config/) 执行 `docker compose up --build` 和 `python scripts/demo.py`，打开 http://localhost:8500/ui 看看 Services 和 Key/Value 两个页面。
2. **对比两种下线**：按 README 里的命令，分别 `stop` 和 `kill` 一个实例，在 Consul 控制台上观察它消失的速度有什么不同，解释原因。
3. **改成读多个配置**：给库存服务加一份「所有服务共享」的配置 `config/application/data`（比如 `common.support-phone: 400-123-4567`），让 Java 版和 Python 版都能读到。提示：Spring Cloud Consul 默认就会读 `config/application/data`，Python 版要多监听一个 key。
4. **按元数据灰度**：给 Java 实例的元数据加一个 `version: v2`，修改 Python 版的 `/call/stock/{sku}`，让带请求头 `X-Canary: true` 的请求只调用 `version=v2` 的实例。
5. **思考题**：一家公司有 12 个 Java 微服务、3 个 Python 服务，全部部署在阿里云 ECS 上，没有 Kubernetes。他们现在用 Eureka 做注册中心，配置写在每个项目的 `application.yml` 里。运营抱怨每次改秒杀开关都要等开发发版。请给出你的改造方案。

<details>
<summary>练习 2 参考答案</summary>

- `docker compose stop`：Docker 先给程序发 SIGTERM 信号，Spring 和 FastAPI 收到后执行关闭流程，其中包括「主动从 Consul 注销」，所以 Consul 里立刻少一个实例。
- `docker compose kill`：Docker 直接发 SIGKILL，程序立刻死掉，没有机会执行任何代码。Consul 并不知道它死了，要等下一次健康检查失败（最多 5 秒）才变成 critical（不健康），从健康名单里消失；30 秒（`DeregisterCriticalServiceAfter`）后才被彻底注销。

这就是为什么既要有「主动注销」（正常发布时零感知），又要有「健康检查」（兜底处理意外崩溃）。

</details>

<details>
<summary>练习 3 参考思路</summary>

- Java：Spring Cloud Consul 默认会依次读 `config/application/data`（所有服务共享）和 `config/inventory-service/data`（本服务专属），后者优先级更高。所以 Java 版只需要往 Consul 里写一个 `config/application/data`，再写一个 `@ConfigurationProperties(prefix = "common")` 的类即可。
- Python：再起一个 `watch_config` 任务监听 `config/application/data`，把两份配置合并，专属配置覆盖共享配置。注意合并时同样要「整体替换」。

</details>

<details>
<summary>练习 4 参考思路</summary>

```python
@app.get("/call/stock/{sku}")
async def call_stock(sku: str, request: Request):
    instances = await consul.healthy_instances(SERVICE_NAME)
    if request.headers.get("x-canary") == "true":
        instances = [i for i in instances if i.get("version") == "v2"] or instances   # 没有 v2 就退回全部
    ...
```

`healthy_instances` 里要把 `Meta` 里的 `version` 也取出来。这就是「按元数据路由」，灰度发布、同机房优先、按租户隔离都是这个思路。Java 里可以自定义一个 `ServiceInstanceListSupplier` 来实现同样的过滤。

</details>

<details>
<summary>练习 5 参考思路</summary>

- **注册中心**：Eureka 已停止开发，建议迁到 **Nacos**（团队以 Java 为主，Spring Cloud Alibaba 迁移成本低）。迁移可以分步：先让服务同时注册到 Eureka 和 Nacos（双注册），调用方逐个切到 Nacos 发现，最后下掉 Eureka。
- **配置中心**：同样用 Nacos。先只把「运营经常要改」的配置（秒杀开关、活动文案、限流阈值）挪进去，做成动态刷新；数据库地址、线程池等基础配置暂时留在文件里。
- **Python 服务**：用 `nacos-sdk-python` 或直接调 Nacos 的 HTTP Open API 注册和读配置。
- **治理**：生产命名空间的配置修改要走审批；重要开关先灰度到一台实例验证；保留历史版本方便回滚。
- **部署**：Nacos 集群 3 个节点 + MySQL 存储；或者直接用阿里云 MSE 托管版，省掉运维。
- **重新评估的信号**：如果将来迁移到 Kubernetes，服务发现可以交给 K8s Service，Nacos 只保留配置中心。

</details>

---

**上一节**：[4.7 Nginx 与 API 网关](./07-nginx-gateway.md) ｜ **下一节**：[4.9 Docker 与 Kubernetes：从「能跑」到「能扩」](./09-docker-kubernetes.md)
