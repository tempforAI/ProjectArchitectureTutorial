# 4.9 Docker 与 Kubernetes：从「能跑」到「能扩」

> 📺 配套视频：[videos/ch04-09-docker-kubernetes.mp4](../../videos/ch04-09-docker-kubernetes.mp4) ｜ 💻 代码：[code/04-tools/docker-k8s](../../code/04-tools/docker-k8s/)

学完这一节，你应该能回答：

1. 「在我电脑上明明能跑」这个老问题，Docker 是怎么解决的？镜像、容器、仓库分别是什么？
2. 一个合格的 Dockerfile 长什么样？多阶段构建、构建缓存、非 root 用户各解决什么问题？
3. 有了 Docker 为什么还要 Kubernetes？Pod、Deployment、Service、ConfigMap、HPA 分别管什么？
4. 存活探针、就绪探针、启动探针有什么区别？滚动更新时怎么做到一个请求都不丢？
5. **docker compose、Kubernetes、云托管容器服务怎么选？什么时候根本不需要 Kubernetes？**

---

## 4.9.1 一句话认识：「标准料理包」和「连锁店运营总监」

你的连锁餐厅要在全国开 50 家分店。总部遇到两个问题：

**问题一：每家店做出来的味道不一样。** 总部的招牌红烧肉，到了城东店偏咸，到了城西店偏甜。一查原因：城东用的是另一个牌子的酱油，城西的锅火力大，城北的厨师自己加了糖。菜谱是同一份，可「环境」不一样。

总部的办法是做**标准料理包**：把食材、调料按比例配好，连同菜谱和加热说明一起封装进一个盒子。分店不用管酱油是什么牌子，拆开盒子按说明加热，味道一模一样。

**问题二：店多了，人手调度忙不过来。** 双十一订单暴涨，城东店的厨师不够；城西店有个厨师病了没人顶班；新菜谱上线要一家一家店去培训。总部派人一家家打电话，根本管不过来。

总部的办法是请一位**运营总监**：你只需要告诉他「每家店至少 2 个厨师，忙的时候最多加到 10 个」，剩下的他自己盯着。谁病了他马上安排人顶上；哪家店忙了他就调人过去；新菜谱上线，他一家店一家店地换，保证每时每刻都有店在营业。

| 连锁餐厅 | 它干什么 | 对应软件里的 |
| --- | --- | --- |
| **标准料理包** | 食材、调料、菜谱、加热说明一起封装，到哪都一个味 | **Docker 镜像**：代码、运行时（JDK、Python）、依赖、启动命令一起打包 |
| **正在加热的一份料理包** | 料理包拆开放进锅里，就是一份正在做的菜 | **容器**：镜像跑起来的一个实例 |
| **中央仓库** | 存放各种料理包，分店按编号来领 | **镜像仓库**：Docker Hub、Harbor、云厂商的镜像仓库 |
| **运营总监** | 你只说「要几个人、忙了怎么办」，他负责排班、补位、扩人、换菜谱 | **Kubernetes**（简称 K8s）：容器编排平台 |

一句话：

- **Docker 解决「能跑」**：同一个镜像，在你的电脑、测试服务器、生产服务器上跑出来一模一样。
- **Kubernetes 解决「能扩」**：成百上千个容器，自动调度、自动补位、自动扩缩、不停机发布。

---

## 4.9.2 没有容器的时候：「在我电脑上明明能跑」

回到电商系统。商品服务开发完了，要部署到生产环境的 3 台服务器上。没有容器时，部署是这样的：

1. 运维登录每台服务器，确认装的是 JDK 17（结果有一台是 JDK 11，启动报错）；
2. 把 jar 包传上去，写一个启动脚本，`nohup java -jar ... &`；
3. 配置文件手动改一下数据库地址（第三台忘改了，连到了测试库）；
4. Python 写的推荐服务更麻烦：服务器上的 Python 是 3.8，依赖要 3.12；系统里另一个程序依赖的 numpy 版本和它冲突……

这时候你会听到一句经典台词：**「在我电脑上明明能跑！」**

就算部署成功了，日常运维的麻烦还在后面：

| 场景 | 没有容器和编排时怎么办 | 问题 |
| --- | --- | --- |
| 双十一要从 3 台扩到 10 台 | 采购服务器、装环境、传包、改 Nginx 配置 | 要提前几天准备，大促结束后机器闲着浪费 |
| 半夜一个进程挂了 | 等报警，运维爬起来登录服务器手动重启 | 恢复时间以小时计 |
| 发布新版本 | 一台台停服务、换包、启动 | 发布期间部分请求失败；出了问题回滚也要一台台来 |
| 一台服务器硬件故障 | 手动把上面的服务挪到别的机器 | 要知道上面跑了哪些服务、怎么部署的 |
| 测试环境和生产环境不一致 | 靠文档记录「生产环境装了什么」 | 文档永远是过时的 |

这些问题的根源有两个：**环境不可复制**和**运维靠人工**。Docker 解决前者，Kubernetes 解决后者。

---

## 4.9.3 Docker：把「环境」也一起打包

### 三个核心概念

```mermaid
flowchart LR
    D[Dockerfile<br/>菜谱：怎么做料理包] -- docker build --> I[镜像 Image<br/>封好的料理包<br/>只读、带版本号]
    I -- docker push --> R[(镜像仓库 Registry<br/>中央仓库)]
    R -- docker pull --> I2[镜像]
    I2 -- docker run --> C1[容器 Container 1]
    I2 -- docker run --> C2[容器 Container 2]
```

| 概念 | 一句话 | 类比 |
| --- | --- | --- |
| **Dockerfile** | 一个文本文件，写着「从什么基础环境开始、装什么、拷什么、怎么启动」 | 料理包的制作菜谱 |
| **镜像（Image）** | 按 Dockerfile 构建出来的只读包，带版本号（tag），比如 `shop/product-java:1.0.0` | 封好的料理包 |
| **容器（Container）** | 镜像跑起来的实例，一个镜像可以同时跑很多个容器 | 正在锅里加热的那份 |
| **镜像仓库（Registry）** | 存放和分发镜像的地方 | 中央仓库 |

### 容器和虚拟机有什么不同

很多人第一反应是「这不就是虚拟机吗」。不一样：

| | 虚拟机 | 容器 |
| --- | --- | --- |
| 隔离方式 | 每个虚拟机有一个完整的操作系统 | 所有容器共享宿主机的操作系统内核，只隔离进程、文件、网络 |
| 启动速度 | 分钟级（要启动整个操作系统） | 秒级（只是启动一个进程） |
| 体积 | 几个 GB | 几十到几百 MB |
| 一台机器能跑多少 | 几个到十几个 | 几十到上百个 |
| 隔离强度 | 强 | 比虚拟机弱，同一内核 |

打个比方：虚拟机是**给每道菜单独盖一间厨房**；容器是**一间大厨房里隔出很多个独立灶台**，共用水电煤气，但每个灶台的食材、锅具互不干扰。

容器本质上就是**一个被隔离起来的普通进程**。理解这一点很重要，后面讲的「1 号进程收信号」「内存超了被杀」都源于此。

---

## 4.9.4 写好一个 Dockerfile

能跑起来的 Dockerfile 很好写，写好一个需要注意几件事。先看一个**能跑但不好**的版本：

```dockerfile
# 反面例子：能跑，但问题很多
FROM maven:3.9-eclipse-temurin-17
COPY . /src
WORKDIR /src
RUN mvn package -DskipTests
CMD sh -c "java -jar target/product-service.jar"
```

问题有四个：

1. **镜像太大**：最终镜像里带着 Maven、JDK、几百 MB 的依赖缓存，但运行只需要 JRE 和一个 jar；
2. **缓存失效**：`COPY . /src` 在前，改一行代码整个依赖都要重新下载，构建一次几分钟；
3. **以 root 身份运行**：应用一旦被攻破，攻击者在容器里就是 root；
4. **收不到停止信号**：`sh -c` 启动时 1 号进程是 `sh`，K8s 发来的停止信号（SIGTERM）发给了 `sh`，`java` 收不到，没法优雅停机，最后被强杀。

改进后的版本（范例代码 `java/Dockerfile`，去掉了部分注释）：

```dockerfile
# ---------- 第一阶段：编译 ----------
FROM maven:3.9-eclipse-temurin-17 AS build
WORKDIR /src
COPY pom.xml .
RUN mvn -q dependency:go-offline          # 依赖单独一层：pom.xml 不变就用缓存
COPY src ./src
RUN mvn -q package -DskipTests \
    && java -Djarmode=tools -jar target/product-service.jar extract --layers --launcher --destination target/extracted

# ---------- 第二阶段：运行 ----------
FROM eclipse-temurin:17-jre               # 只要 JRE，不要 JDK 和 Maven
WORKDIR /app
RUN groupadd --system app && useradd --system --gid app --no-create-home app
COPY --from=build /src/target/extracted/dependencies/ ./
COPY --from=build /src/target/extracted/spring-boot-loader/ ./
COPY --from=build /src/target/extracted/snapshot-dependencies/ ./
COPY --from=build /src/target/extracted/application/ ./
USER app                                   # 不用 root 运行
EXPOSE 8080
ENV JAVA_TOOL_OPTIONS="-XX:MaxRAMPercentage=75 -XX:+ExitOnOutOfMemoryError"
ENTRYPOINT ["java", "org.springframework.boot.loader.launch.JarLauncher"]
```

逐条对应前面的问题：

| 技巧 | 写法 | 解决什么 |
| --- | --- | --- |
| **多阶段构建** | 两个 `FROM`，第二阶段用 `COPY --from=build` 只拷产物 | 编译工具不进最终镜像，镜像从近 1GB 降到一百多 MB（压缩后） |
| **利用层缓存** | 先拷 `pom.xml` 下载依赖，再拷源码 | 只改代码时，依赖那一层直接用缓存，重建只要几秒 |
| **分层 jar** | `jarmode=tools extract --layers` 把依赖和业务代码拆成不同的层 | 发新版本时，只需要推送和拉取最上面那一小层 |
| **非 root 用户** | `useradd` + `USER app` | 减小被攻破后的影响 |
| **exec 形式启动** | `ENTRYPOINT ["java", ...]`（JSON 数组），不是 `sh -c` | `java` 是 1 号进程，能收到 SIGTERM，优雅停机才会生效 |
| **JVM 感知容器内存** | `-XX:MaxRAMPercentage=75` | 堆按容器内存上限的 75% 算，留出堆外内存，避免被 OOMKilled |

> **为什么要专门设置 JVM 内存？** 容器的内存上限一旦超过，进程会被操作系统直接杀掉（K8s 里显示为 `OOMKilled`），连异常日志都没有。JVM 的内存不只是堆，还有元空间、线程栈、直接内存等。如果堆设得和容器上限一样大，一定会超。Java 17 能自动识别容器的限制，我们只需要告诉它「堆用多少比例」。范例里给容器 512MB，实测 JVM 的最大堆是 371MB。

Python 版（`python/Dockerfile`）思路一样：第一阶段在虚拟环境里 `pip install`，第二阶段只拷贝虚拟环境和代码。

```dockerfile
FROM python:3.12-slim AS build
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

FROM python:3.12-slim
WORKDIR /app
RUN groupadd --system app && useradd --system --gid app --no-create-home app
COPY --from=build /opt/venv /opt/venv
COPY app ./app
ENV PATH="/opt/venv/bin:$PATH" PYTHONUNBUFFERED=1
USER app
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8090", "--timeout-graceful-shutdown", "20"]
```

`PYTHONUNBUFFERED=1` 这一行值得一提：容器的日志靠的是标准输出，Python 默认会把输出攒在缓冲区里，不设置的话你会发现 `docker logs` 半天看不到日志。

最后别忘了 `.dockerignore`，把 `target/`、`__pycache__/`、`.git/` 排除掉，否则它们会被发送给 Docker 构建，既慢又可能把不该进镜像的东西带进去。

---

## 4.9.5 docker compose：一台机器上的编排

一个系统通常不止一个服务，还有 Nginx、Redis、MySQL。一个个 `docker run` 太麻烦，**docker compose** 用一个 yaml 文件描述「这一组容器」，一条命令全部启动。前面几节的范例你已经用过很多次了。

范例的 `docker-compose.yml` 把商品服务的 Java 版、Python 版和一个 Nginx 入口编排在一起，关键配置：

```yaml
services:
  edge:
    image: nginx:1.27-alpine
    ports: ["${EDGE_PORT:-8000}:80"]
    depends_on:
      product-java:
        condition: service_healthy      # 等健康检查通过再启动
  product-java:
    build: ./java
    image: shop/product-java:1.0.0
    # 故意不写 ports：写死宿主机端口的话，扩到 3 个副本会端口冲突
    healthcheck:
      test: ["CMD", "curl", "-fsS", "http://localhost:8080/actuator/health/readiness"]
      interval: 5s
      start_period: 60s
    deploy:
      resources:
        limits: { cpus: "1", memory: 512M }
    stop_grace_period: 30s
    restart: unless-stopped
```

有了它，单机上就能「手动扩容」：

```bash
docker compose up -d --scale product-java=3
```

实测请求会轮流落到 3 个容器上。不过你会发现 compose 的天花板很明显：

| 能做到 | 做不到 |
| --- | --- |
| 一条命令启动整套环境，开发、测试环境一致 | **跨多台机器**：所有容器只能在一台机器上 |
| 容器挂了原地重启（`restart`） | **机器挂了**：整台机器宕机，上面的服务全没了 |
| 手动 `--scale` 扩副本 | **自动扩缩**：流量涨了要人来敲命令 |
| 健康检查 | **滚动发布**：更新时会有一段时间服务不可用 |

所以 docker compose 非常适合**本地开发、测试环境、单机的小系统**。要跨机器、自动化，就轮到 Kubernetes 了。

---

## 4.9.6 Kubernetes：你说「要什么」，它负责「怎么做」

### 最核心的思想：声明式 + 控制循环

用 Docker 命令管容器是**命令式**的：「启动一个容器」「再启动一个」「停掉这个」。

Kubernetes 是**声明式**的：你只写下**期望状态**，比如「商品服务要跑 2 个副本，每个给 0.25 核 CPU」，提交给 K8s。K8s 里有很多**控制器**，它们不停地做一件事：

```mermaid
flowchart LR
    A[看现在的实际状态<br/>只有 1 个副本在跑] --> B{和期望状态<br/>2 个副本一致吗？}
    B -- 不一致 --> C[动手调整<br/>再启动 1 个]
    C --> A
    B -- 一致 --> D[什么都不做<br/>过一会儿再看]
    D --> A
```

这就是运营总监的工作方式：他不需要你每次打电话说「城东店缺人了快派人」，他自己时刻盯着「每家店至少 2 个厨师」这条规定，少了就补。所以 Pod 挂了自动补、机器宕了自动迁移，都不是特殊功能，而是这个循环的自然结果。

### 七个最常用的对象

| 对象 | 一句话 | 餐厅类比 | 范例文件 |
| --- | --- | --- | --- |
| **Pod** | 最小的部署单位，通常就是一个容器（加上它的网络和存储） | 一个正在干活的厨师 | 由 Deployment 自动创建 |
| **Deployment** | 管理一组相同的 Pod：要几个副本、怎么滚动升级、怎么回滚 | 「城东店要 2 个红烧肉厨师」这条排班规定 | `k8s/10-product-java.yaml` |
| **Service** | 给一组 Pod 一个固定的名字和地址，自动负载均衡，只转发给就绪的 Pod | 店里的点餐台：客人只找点餐台，不管后厨是哪个厨师做 | 同上 |
| **ConfigMap / Secret** | 存放配置和敏感信息，注入到容器的环境变量或文件 | 贴在后厨的「今日特价」和锁在柜子里的「保险箱密码」 | `k8s/01-configmap.yaml`、`02-secret.yaml` |
| **Ingress** | 集群的大门，按域名和路径把外部请求转给内部的 Service | 商场大门的指示牌 | `k8s/50-ingress.yaml` |
| **HPA** | 按 CPU 等指标自动调整副本数 | 「排队超过 20 人就加厨师」的规定 | `k8s/30-hpa.yaml` |
| **Namespace** | 把集群划分成几个区域，名字、权限、配额隔离 | 商场里的不同楼层 | `k8s/00-namespace.yaml` |

把它们放在一起，一个请求的路径是这样的：

```mermaid
flowchart LR
    U[用户] --> ING[Ingress<br/>java.shop.local]
    ING --> SVC[Service<br/>product-java]
    SVC --> P1[Pod 1<br/>就绪]
    SVC --> P2[Pod 2<br/>就绪]
    SVC -. 不转发 .-> P3[Pod 3<br/>预热中，未就绪]
    DEP[Deployment<br/>replicas: 2~10] -. 管理 .-> P1
    DEP -. 管理 .-> P2
    DEP -. 管理 .-> P3
    HPA[HPA<br/>CPU > 60% 就加] -. 调整副本数 .-> DEP
    CM[ConfigMap / Secret] -. 注入配置 .-> P1
```

注意 Service 和 Pod 之间靠的是**标签（label）**匹配：Service 的 `selector: {app: product-java}` 会找到所有带这个标签、并且**就绪**的 Pod。这个松耦合的设计很灵活，但也是最常见的出错点：标签写错一个字母，Service 后面就一个 Pod 都没有，而且不报错。

### 和上一节的注册中心是什么关系

上一节讲的注册中心，K8s 里自带了：Service 就是服务发现（用服务名 `product-java` 就能访问），就绪探针就是健康检查，ConfigMap 就是一个简单的配置中心。所以**已经上了 K8s 的团队，很多时候不需要再部署 Nacos、Consul**，除非你需要配置的热更新、灰度、审计这些高级功能。

---

## 4.9.7 三种探针和优雅停机：一个请求都不丢

这一部分是从「能跑」到「跑得稳」的关键，也是面试高频题。

### 三种探针

K8s 会定期「体检」每个容器，有三种体检，作用完全不同：

| 探针 | 问的问题 | 失败了会怎样 | 范例里查什么 |
| --- | --- | --- | --- |
| **启动探针** startupProbe | 「启动完了吗？」 | 在它成功之前，另外两个探针不开始；超过次数还没成功就重启 | `/actuator/health/liveness`，最多给 2 分钟 |
| **就绪探针** readinessProbe | 「现在能接客吗？」 | 从 Service 里**摘掉**，不再转流量过来，**不重启** | `/actuator/health/readiness`，预热中、手动下线时返回 503 |
| **存活探针** livenessProbe | 「还活着吗？卡死了没有？」 | **重启容器** | `/actuator/health/liveness` |

用餐厅来类比：

- **启动探针**：新厨师刚到岗，先换衣服洗手，这段时间别催他；
- **就绪探针**：厨师在备料，暂时别给他派单，但他没出问题，不用换人；
- **存活探针**：厨师晕倒了，叫不醒，换一个人来。

最容易犯的错是**把就绪和存活混为一谈**。比如把「数据库能不能连上」放进存活探针：数据库抖动 30 秒，所有 Pod 的存活探针同时失败，K8s 把它们全部重启，重启又要预热，小故障变成了全站宕机。正确做法是：

- **存活探针只检查进程自己**（能响应 HTTP 就说明没卡死）；
- **就绪探针检查「能不能正常服务」**（预热完了没有、被手动下线了没有）。

范例里 Spring Boot 的配置：

```yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
      group:
        readiness:
          include: readinessState,traffic   # traffic 是我们自己的「接客开关」
        liveness:
          include: livenessState            # 只看进程本身
```

`traffic` 就是范例里的 `TrafficSwitch.java`，一个自定义的健康指示器：应用启动后先预热几秒（模拟加载缓存），这段时间返回 `OUT_OF_SERVICE`；也可以通过 `POST /admin/ready?value=false` 手动让它下线。实测：

```
启动后前几秒：{"status":"OUT_OF_SERVICE", ... "reason":"warming_up"} 503
预热完成后：  {"status":"UP", ...} 200
手动下线后：  就绪探针 503，存活探针仍然 200
```

为什么 Java 服务一定要配启动探针？范例的 Java 服务在测试机上启动花了 20 秒。如果只配存活探针，`initialDelaySeconds` 设短了会在启动过程中被判定为「卡死」然后重启，重启又要 20 秒，永远起不来；设长了，真卡死时又要等很久才重启。启动探针把「启动阶段」和「运行阶段」分开处理，两全其美。

### 滚动更新和优雅停机

发布新版本时，K8s 默认做**滚动更新**：起一个新 Pod，等它就绪，再停一个旧 Pod，如此反复。范例的配置是：

```yaml
strategy:
  type: RollingUpdate
  rollingUpdate:
    maxSurge: 1          # 最多比期望副本数多 1 个
    maxUnavailable: 0    # 任何时候可用副本数都不少于期望值
```

但「停一个旧 Pod」这一步有个坑。K8s 删除 Pod 时，两件事是**同时**开始的：

1. 通知各处「把这个 Pod 从 Service 里摘掉」，这需要一点时间传到每个节点；
2. 给容器发 SIGTERM 信号。

如果应用收到 SIGTERM 马上就退出，那么在摘除生效之前打过来的请求就会失败。范例里实测：发送 SIGTERM 之后，新请求立刻被拒绝（`000`），而正在处理的请求能正常完成。所以完整的优雅停机要三样东西配合：

```mermaid
sequenceDiagram
    participant K as Kubernetes
    participant S as Service（负载均衡）
    participant P as 旧 Pod
    K->>S: 1. 把旧 Pod 从名单里摘掉（需要一点时间生效）
    K->>P: 1. 同时执行 preStop：sleep 5
    Note over P: 这 5 秒里还可能有请求进来，照常处理
    K->>P: 2. preStop 结束，发送 SIGTERM
    Note over P: 优雅停机：不接新请求<br/>把手上的请求做完（最多 20 秒）
    P-->>K: 3. 进程退出
    Note over K: 如果 30 秒（terminationGracePeriodSeconds）<br/>还没退出，发 SIGKILL 强杀
```

| 配置 | 在哪 | 作用 |
| --- | --- | --- |
| `preStop: sleep 5` | Deployment | 先等摘除生效，再开始停机 |
| `server.shutdown: graceful` + `timeout-per-shutdown-phase: 20s` | Spring Boot | 收到 SIGTERM 后把正在处理的请求做完 |
| `--timeout-graceful-shutdown 20` | uvicorn | Python 版同上 |
| `terminationGracePeriodSeconds: 30` | Deployment | 总时限，必须大于 5 + 20 |
| exec 形式的 `ENTRYPOINT` / `CMD` | Dockerfile | 让应用作为 1 号进程收到 SIGTERM |

这几个数字是联动的，改一个要检查其他几个。范例里的 `scripts/check_k8s.py` 就会检查 `terminationGracePeriodSeconds > preStop + 应用停机时间`。

---

## 4.9.8 完整例子：大促前把商品服务搬上 Kubernetes

### 第 0 步：需求

电商平台的商品服务目前跑在 3 台虚拟机上，每次大促都要提前一周申请机器、手动部署。今年的目标：

1. 平时 2 个副本，大促流量上来时**自动扩容**，最多 10 个；流量下去后自动缩回；
2. 发布新版本**不停机**，出问题能一键回滚；
3. 任何一个实例挂掉，**自动补上**，不需要人半夜起来；
4. 同一个镜像跑开发、测试、生产，配置通过环境注入；
5. Java 版和 Python 版（推荐团队写的）用同一套部署规范。

### 第 1 步：选型

| 问题 | 选择 | 理由 |
| --- | --- | --- |
| 打包方式 | **Docker 镜像** | 业界标准，所有平台都支持 |
| 本地和测试环境 | **docker compose** | 一条命令拉起整套环境，开发同学不用学 K8s |
| 生产环境编排 | **Kubernetes** | 需要多机、自动扩缩、滚动发布、自愈 |
| 集群从哪来 | **云厂商托管的 K8s**（阿里云 ACK、腾讯云 TKE、AWS EKS 等） | 控制面由云厂商维护，团队只管自己的应用 |
| 本地学习用的集群 | **kind** 或 **minikube** | 在自己电脑上就能跑一个 K8s |
| yaml 管理 | **Kustomize**（kubectl 自带） | 先用最简单的，以后环境多了再考虑 Helm |

### 第 2 步：改造应用，让它「适合容器」

应用代码几乎不用改业务逻辑，要改的是这几件事（这些原则常被总结为「十二要素应用」）：

**一、配置全部来自环境变量。** Java 版用 `@ConfigurationProperties`，Spring Boot 会自动把环境变量 `APP_PROMO_BANNER` 对应到 `app.promo-banner`：

```java
@ConfigurationProperties(prefix = "app")
public record AppProperties(
        String version,          // 镜像版本，滚动更新时用来看打到的是新版还是旧版
        String promoBanner,      // 活动文案，来自 ConfigMap
        int lowStockThreshold,   // 库存预警线，来自 ConfigMap
        String dbPassword,       // 数据库密码，来自 Secret，绝不打印明文
        int warmupSeconds        // 启动后预热几秒才接流量
) {
}
```

**二、提供两个探针接口，并且分开。** Java 版靠 Actuator 加一个自定义的 `HealthIndicator`：

```java
@Component("traffic")
public class TrafficSwitch implements HealthIndicator {
    private volatile Instant readyAt = null;      // 应用完全启动前是 null
    private volatile boolean manualOff = false;

    @EventListener(ApplicationReadyEvent.class)
    public void startWarmup() {                   // Web 服务器起来后开始计算预热时间
        this.readyAt = Instant.now().plusSeconds(warmupSeconds);
    }

    @Override
    public Health health() {
        if (!warmedUp()) return Health.outOfService().withDetail("reason", "warming_up").build();
        if (manualOff)   return Health.outOfService().withDetail("reason", "manual_off").build();
        return Health.up().build();
    }
}
```

**三、优雅停机。** Java 版在 `application.yml` 里加两行：

```yaml
server:
  shutdown: graceful
spring:
  lifecycle:
    timeout-per-shutdown-phase: 20s
```

**四、日志输出到标准输出**，不要写到容器里的文件。Spring Boot 默认就是这样；容器里的文件随容器一起消失，而标准输出会被 Docker 和 K8s 收集起来（下一节的可观测性会讲怎么集中收集）。

**五、无状态。** 不要把用户会话、上传的文件存在容器的本地磁盘上，副本随时会被销毁和重建。会话放 Redis，文件放对象存储。

### 第 3 步：Python 版，同样的规范

Python 版用 FastAPI 实现同样的接口。有意思的一点：探针路径**故意和 Spring Boot 保持一致**，这样 K8s 的 yaml 两种语言写法一模一样，运维写模板不用一个服务一个样。

```python
VERSION = os.getenv("APP_VERSION", "1.0.0")
PROMO_BANNER = os.getenv("APP_PROMO_BANNER", "日常价")
WARMUP_SECONDS = int(os.getenv("APP_WARMUP_SECONDS", "3"))

@app.get("/actuator/health/liveness")
def liveness():
    # 只回答「进程活着」，千万别在这里检查数据库
    return {"status": "UP"}

@app.get("/actuator/health/readiness")
def readiness():
    ok, reason = traffic_status()          # 预热没完成、或被手动下线，都算暂时不能接客
    if ok:
        return {"status": "UP"}
    return JSONResponse(status_code=503, content={"status": "OUT_OF_SERVICE", "reason": reason})
```

优雅停机交给 uvicorn 的 `--timeout-graceful-shutdown 20` 参数，写在 Dockerfile 的 `CMD` 里。

还有一个 Python 特有的坑：`os.cpu_count()` 在容器里返回的是**宿主机**的核数。范例里给容器限制了 0.5 核，`/api/info` 返回的 `cpus` 仍然是 4。如果你按这个数开 4 个 worker，它们会挤在 0.5 核上互相抢。所以 Python 服务的 worker 数要按 K8s 的 `limits.cpu` 自己算。Java 17 则能正确识别，范例里限制 1 核时 `availableProcessors()` 返回 1。

### 第 4 步：写 Kubernetes 配置

`k8s/` 目录下按编号排列，`kustomization.yaml` 把它们串起来，`kubectl apply -k k8s/` 一次创建。核心是 Deployment（节选，完整注释看文件）：

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: product-java
  namespace: shop
spec:
  replicas: 2
  selector:
    matchLabels: { app: product-java }       # 必须和下面 Pod 的标签对得上
  strategy:
    rollingUpdate: { maxSurge: 1, maxUnavailable: 0 }
  template:
    metadata:
      labels: { app: product-java, version: "1.0.0" }
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: app
          image: shop/product-java:1.0.0       # 明确的版本号，不用 latest
          ports: [{ name: http, containerPort: 8080 }]
          envFrom:
            - configMapRef: { name: product-config }
            - secretRef: { name: product-secret }
          resources:
            requests: { cpu: 250m, memory: 512Mi }   # 调度和 HPA 都按它算
            limits:   { cpu: "1",  memory: 512Mi }
          startupProbe:
            httpGet: { path: /actuator/health/liveness, port: http }
            periodSeconds: 3
            failureThreshold: 40                     # 给启动留 2 分钟
          readinessProbe:
            httpGet: { path: /actuator/health/readiness, port: http }
            periodSeconds: 5
          livenessProbe:
            httpGet: { path: /actuator/health/liveness, port: http }
            periodSeconds: 10
            failureThreshold: 3
          lifecycle:
            preStop: { exec: { command: ["sleep", "5"] } }
```

**resources 的 requests 和 limits** 是新手最容易糊涂的地方：

| | requests（预订） | limits（上限） |
| --- | --- | --- |
| 含义 | 「我至少需要这么多」 | 「我最多只能用这么多」 |
| 谁用它 | 调度器按它找有空位的机器；HPA 按它算使用率 | 运行时强制执行 |
| CPU 超了 | 可以超过 requests，有空闲就用 | 超过 limits 会被限速（变慢，不会死） |
| 内存超了 | 可以超过 requests | 超过 limits 直接被杀（`OOMKilled`） |

然后是 HPA：

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
spec:
  scaleTargetRef: { apiVersion: apps/v1, kind: Deployment, name: product-java }
  minReplicas: 2
  maxReplicas: 10
  metrics:
    - type: Resource
      resource:
        name: cpu
        target: { type: Utilization, averageUtilization: 60 }
  behavior:
    scaleUp:   { stabilizationWindowSeconds: 0 }      # 扩容要快
    scaleDown: { stabilizationWindowSeconds: 300 }    # 缩容要慢，观察 5 分钟
```

HPA 的计算公式很简单：**期望副本数 = 当前副本数 × 当前 CPU 使用率 ÷ 目标使用率**，向上取整。比如 2 个副本，平均 CPU 用到了 requests 的 150%，目标是 60%：2 × 150 ÷ 60 = 5，扩到 5 个。

注意「使用率」的分母是 `requests.cpu`。忘了写 requests，HPA 就会一直显示 `<unknown>`，大促时根本不扩容，而且 apply 的时候不会报任何错。

其余几个文件：

- `01-configmap.yaml`、`02-secret.yaml`：配置和密码。**Secret 默认只是 base64 编码，不是加密**，真实项目不要提交到 Git；
- `40-pdb.yaml`：PodDisruptionBudget，运维升级节点时保证至少还有 1 个 Pod 在跑；
- `50-ingress.yaml`：按域名 `java.shop.local`、`python.shop.local` 把外部请求转进来。Ingress 只是规则，真正干活的 Ingress Controller 最常见的就是 ingress-nginx，也就是 4.7 节讲的 Nginx。

### 第 5 步：跑起来

**单机：docker compose。**

```bash
cd code/04-tools/docker-k8s
docker compose up -d --build
docker compose up -d --scale product-java=3
python scripts/demo.py http://localhost:8000/java
```

实测输出：

```
[1] 这个容器拿到的配置：GET http://localhost:8000/java/api/info
    200 {"hostname": "3666caecb134", "version": "1.0.0", "lang": "java", "promo_banner": "双十一大促",
         "low_stock_threshold": 10, "db_password_set": true, "cpus": 1, "max_heap_mb": 371}

[2] 连续请求 12 次商品详情，看看落在哪些副本上
    db666eb488e2                             5 次
    3666caecb134                             5 次
    f505304ec468                             2 次
    共 3 个副本在接客
```

另外几项实测：容器内以 `uid=999(app)` 运行；`docker stop` 只用了约 2.7 秒就停下来（说明 SIGTERM 送到了应用），停止前正在处理的 2 秒长请求都返回了 200。

**集群：kind 或 minikube。** 步骤在范例 README 里写得很详细，主线是：

```bash
kind create cluster --name shop
docker compose build
kind load docker-image shop/product-java:1.0.0 shop/product-python:1.0.0 --name shop
kubectl apply -k k8s/
kubectl -n shop get pods -w
```

然后亲手体验几件 K8s 才能做到的事：

```bash
kubectl -n shop delete pod -l app=product-java --wait=false   # 删掉 Pod，马上自动补回来
kubectl -n shop set env deployment/product-java APP_VERSION=1.1.0   # 滚动更新
kubectl -n shop rollout undo deployment/product-java          # 一键回滚
python scripts/demo.py http://java.shop.local --load 180      # 压测，另一个终端 kubectl -n shop get hpa -w
```

**没有集群也能检查配置。** 配置写错是 K8s 最常见的问题，而且很多错 apply 时不报错。范例提供了两层离线检查：

```bash
kubernetes-validate --strict k8s/1*.yaml ...    # 按官方 Schema 检查字段名、类型
python scripts/check_k8s.py                     # 检查文件之间是否对得上
```

`check_k8s.py` 会检查 Service 的标签能不能匹配到 Pod、`targetPort` 是不是容器真实的端口、HPA 的目标有没有写 `requests.cpu`、优雅停机的几个时间是否矛盾等。它的 `--self-test` 会故意改坏三处，实测能发现 5 个问题，证明检查不是摆设。

---

## 4.9.9 同类工具怎么选

### 一张大表

| 工具 | 定位 | 优点 | 代价 | 适合 |
| --- | --- | --- | --- | --- |
| **Docker** | 构建和运行容器 | 生态最大，文档最多，事实标准 | Docker Desktop 对大公司商用收费 | **几乎所有团队** |
| **Podman** | Docker 的替代品 | 不需要后台守护进程，默认非 root，命令和 Docker 兼容 | 生态和工具链略少 | 对安全要求高、红帽系 Linux |
| **containerd** | 底层容器运行时 | 轻量，K8s 默认使用 | 不适合人直接用 | K8s 节点（你通常不用直接接触） |
| **docker compose** | 单机多容器编排 | 简单，一个文件描述整套环境 | 只能单机，没有自动扩缩 | **本地开发、测试环境、单机小系统** |
| **Kubernetes** | 集群容器编排 | 自动扩缩、自愈、滚动发布，事实标准 | 学习曲线陡，概念多，自建运维成本高 | **服务多、需要弹性的中大型系统** |
| **K3s** | 轻量版 K8s | 一个二进制，内存占用小，和 K8s 兼容 | 大规模场景不如标准 K8s | 边缘设备、小集群、学习 |
| **Docker Swarm** | Docker 自带的集群编排 | 比 K8s 简单得多 | 社区萎缩，功能少 | 不推荐新项目使用 |
| **Nomad** | HashiCorp 的调度器 | 简单，能调度容器也能调度普通进程 | 生态远不如 K8s | 已经用 HashiCorp 全家桶的团队 |
| **云托管 K8s**（ACK、TKE、EKS、GKE） | 云厂商维护控制面的 K8s | 不用自己维护 Master，和云的负载均衡、存储打通 | 按量付费；有一定的云厂商绑定 | **想用 K8s 但不想自己运维集群** |
| **Serverless 容器**（Cloud Run、阿里云 SAE、ECS Fargate） | 只给镜像，其他全托管 | 完全不用管机器和集群，按请求计费，能缩到 0 | 定制能力弱，冷启动 | **小团队、流量起伏大、不想碰 K8s** |
| **Helm** | K8s 的「包管理器」 | 模板化，社区有大量现成的 Chart（装 Redis、Prometheus 一条命令） | 模板语法复杂，调试困难 | 安装第三方软件、多环境大量差异 |
| **Kustomize** | K8s yaml 的「补丁」工具 | kubectl 自带，纯 yaml 没有模板语法 | 复杂差异时表达力不如 Helm | **自己的应用、环境差异不大** |
| **kind / minikube** | 本地 K8s 集群 | 在自己电脑上跑 K8s | 只用于学习和测试 | 学习、CI 测试 |

### 怎么选

```mermaid
flowchart TD
    A[要部署一个服务] --> B{需要跨多台机器？<br/>或需要自动扩缩、不停机发布？}
    B -- 否 --> C[单机 + docker compose<br/>或直接用云服务器]
    B -- 是 --> D{团队里有人能运维 K8s？<br/>服务数量多吗？}
    D -- 服务少 / 没人运维 --> E[Serverless 容器<br/>Cloud Run、SAE、Fargate]
    D -- 服务多 / 有人运维 --> F{想自己维护集群？}
    F -- 否 --> G[云托管 K8s<br/>ACK、TKE、EKS、GKE]
    F -- 是，或必须私有化部署 --> H[自建 K8s<br/>小集群、边缘考虑 K3s]
    G --> I{yaml 怎么管？}
    H --> I
    I -- 自己的应用 --> J[Kustomize]
    I -- 安装第三方软件 --> K[Helm]
```

一句话版本：

- **本地开发和测试**：docker compose，没有悬念。
- **小团队、服务少**：先用云服务器 + docker compose，或者 Serverless 容器，别急着上 K8s。
- **服务多、要弹性、有人维护**：云托管 K8s。
- **自建 K8s**：只在必须私有化部署、或者规模大到值得专门组建平台团队时考虑。

---

## 4.9.10 什么时候该引入，什么时候别引入

**Docker 几乎总是值得的。** 它的学习成本很低，带来的环境一致性收益很大。哪怕你只有一台服务器，用 Docker 部署也比直接装 JDK、Python 省心。

**Kubernetes 要慎重。** 它强大，但复杂度也是实打实的。

### 该引入 Kubernetes 的信号

| 信号 | 例子 |
| --- | --- |
| **服务数量多** | 微服务拆到了十几二十个，手工部署每次都要半天 |
| **流量起伏大，需要弹性** | 大促流量是平时的 10 倍，平时机器闲着浪费，大促时又不够 |
| **发布频繁，要求不停机** | 一天发布好几次，每次停机几分钟用户就投诉 |
| **机器多，故障是常态** | 几十台机器，每周都有一两台出问题，靠人工迁移服务太累 |
| **多个团队共用基础设施** | 需要统一的部署规范、资源配额、权限隔离 |

### 先别急着引入的情况

| 情况 | 为什么 | 怎么办 |
| --- | --- | --- |
| **单体应用，一两台服务器** | K8s 自己的控制面就要占几台机器的资源，比你的应用还重 | Docker + compose，或者 Serverless 容器 |
| **团队只有两三个人** | 光是学会排查 K8s 的网络、存储、权限问题就要几个月 | 云服务器 + Docker，或者 Serverless |
| **流量平稳，很少发布** | 自动扩缩、滚动发布用不上 | 固定几台机器 + 简单的发布脚本 |
| **为了「简历好看」** | 复杂度是要长期付出的成本 | 在 kind 上学，生产上用合适的 |
| **有状态的数据库** | 在 K8s 上跑 MySQL、Kafka 需要 StatefulSet、持久卷、备份恢复，难度高很多 | 数据库优先用云厂商的托管服务，K8s 只跑无状态服务 |

对照第 6 章的演进主线：**小面馆阶段**（单体、一台机器）用 Docker 就够了；**大餐厅阶段**（几个服务、几台机器）用 compose 或 Serverless 容器；到了**连锁店阶段**（几十个服务、大促弹性）才是 K8s 真正发挥价值的时候。

---

## 4.9.11 常见误区和坑

| 坑 | 表现 | 怎么避免 |
| --- | --- | --- |
| **用 `latest` 标签** | 今天和明天部署的不是同一个东西；出问题不知道回滚到哪个版本 | 每次构建用明确的版本号，比如 `1.0.0` 或 Git 提交号 |
| **镜像里带了编译工具和源码** | 镜像 1GB 以上，拉取慢，安全扫描一堆漏洞 | 多阶段构建 |
| **改一行代码要重新下载所有依赖** | 每次构建几分钟 | 先拷依赖清单装依赖，再拷源码 |
| **`sh -c` 方式启动** | `docker stop` 要等 10 秒才停；K8s 里每次停止都是被强杀 | 用 exec 形式 `["java", ...]` |
| **以 root 运行** | 安全扫描不通过；被攻破后影响大 | `USER app`，K8s 里加 `runAsNonRoot: true` |
| **Java 被 OOMKilled** | Pod 莫名其妙重启，没有异常日志，`kubectl describe` 里看到 `OOMKilled` | 设置 `MaxRAMPercentage`，内存 limits 留出堆外内存的空间 |
| **存活探针检查外部依赖** | 数据库抖一下，所有 Pod 被同时重启 | 存活探针只检查进程本身，依赖检查放就绪探针（并且要谨慎） |
| **没有启动探针** | Java 启动慢，被存活探针判定为卡死，反复重启起不来（`CrashLoopBackOff`） | 加启动探针，给足启动时间 |
| **没写 `requests.cpu`** | HPA 显示 `<unknown>`，不扩容 | 每个容器都写 requests |
| **Service 标签写错** | 服务访问不通，`kubectl get endpoints` 是空的 | 标签复制粘贴，不要手打；用脚本检查 |
| **发布时有零星报错** | 每次滚动更新都有几个 502 | `preStop: sleep` + 应用优雅停机 + 足够的 `terminationGracePeriodSeconds` |
| **把数据存在容器里** | 容器重建后上传的文件、日志全没了 | 应用无状态，数据放数据库、对象存储；日志输出到标准输出 |
| **把 Secret 当加密** | base64 解码就是明文，提交到 Git 后泄漏 | Secret 文件不进 Git；用 Sealed Secrets、External Secrets 或云密钥管理 |
| **改了 ConfigMap 不生效** | 以为改完就生效，其实 Pod 还在用旧值 | 环境变量方式注入的配置要 `rollout restart`；需要热更新就用配置中心 |
| **limits 设得太小** | CPU 被限速，接口莫名变慢，但 CPU 使用率看起来不高 | 看容器的 CPU 限流指标（下一节的 Prometheus 能看到），合理设置 limits |

---

## 4.9.12 检查清单

**Dockerfile**

- [ ] 用了多阶段构建，最终镜像只有运行时和产物
- [ ] 先拷依赖清单装依赖，再拷源码，利用层缓存
- [ ] 有 `.dockerignore`，排除了 `target/`、`.git/`、`__pycache__/`
- [ ] 用非 root 用户运行
- [ ] `ENTRYPOINT` / `CMD` 用 exec 形式（JSON 数组）
- [ ] Java 设置了 `MaxRAMPercentage`；Python 设置了 `PYTHONUNBUFFERED=1`
- [ ] 基础镜像用了明确的版本，比如 `python:3.12-slim` 而不是 `python`

**应用本身**

- [ ] 配置全部来自环境变量，镜像里没有写死任何环境相关的值
- [ ] 提供了分开的存活探针和就绪探针接口
- [ ] 开启了优雅停机
- [ ] 日志输出到标准输出
- [ ] 无状态：会话、文件不存在本地磁盘

**Kubernetes 配置**

- [ ] 镜像用明确的版本号，不用 `latest`
- [ ] 每个容器都写了 `requests` 和 `limits`
- [ ] 配置了启动探针、就绪探针、存活探针，存活探针不检查外部依赖
- [ ] `terminationGracePeriodSeconds` > `preStop` + 应用停机时间
- [ ] 至少 2 个副本，配置了 PodDisruptionBudget
- [ ] Secret 没有提交到 Git
- [ ] 用 `kubectl apply --dry-run=server` 或离线工具检查过配置

---

## 动手练习

**练习 1（理解）**：一个 Java 服务的 Pod 一直处于 `CrashLoopBackOff` 状态，`kubectl logs` 看到应用每次都是启动到一半就没了，`kubectl describe pod` 里看到 `Liveness probe failed`。最可能是什么原因？怎么改？

<details>
<summary>参考答案</summary>

最可能是**没有配置启动探针，存活探针在应用启动完成之前就开始检查了**。Java 应用启动要十几秒甚至更久，存活探针连续失败几次后 K8s 认为它卡死了，于是重启；重启后又从头启动，又被判定失败，如此循环。

改法：加一个 `startupProbe`，`periodSeconds × failureThreshold` 要大于应用最长的启动时间（范例里是 3 × 40 = 120 秒）。启动探针成功之前，存活探针不会开始检查。

不推荐的改法是把存活探针的 `initialDelaySeconds` 设得很大：启动快的时候白等，真卡死的时候发现得也晚。

</details>

**练习 2（计算）**：商品服务的 HPA 配置是 `minReplicas: 2`、`maxReplicas: 10`、目标 CPU 使用率 60%，每个 Pod 的 `requests.cpu` 是 250m。现在有 3 个副本，每个 Pod 实际用了 400m CPU。HPA 会把副本数调整到多少？如果每个 Pod 实际用了 1500m 呢？

<details>
<summary>参考答案</summary>

第一种情况：使用率 = 400 ÷ 250 = 160%。期望副本数 = 3 × 160 ÷ 60 = 8，扩到 **8 个**。

第二种情况：使用率 = 1500 ÷ 250 = 600%。期望副本数 = 3 × 600 ÷ 60 = 30，但不能超过 `maxReplicas`，所以是 **10 个**。

（第二种情况还有一个问题：`limits.cpu` 是 1 核，也就是 1000m，一个 Pod 实际用不到 1500m，会被限速。题目只是为了练习公式。）

另外注意 `behavior.scaleUp` 里配置了「每 15 秒最多翻一倍」，所以不会一下子从 3 个变成 8 个，而是 3 → 6 → 8 这样逐步扩上去。

</details>

**练习 3（排错）**：小王部署完商品服务，Pod 都是 `Running` 且 `1/1 READY`，但是通过 Service 访问一直连接失败。`kubectl -n shop get endpoints product-java` 显示 `<none>`。他的 yaml 是这样的，问题出在哪？

```yaml
# Deployment
  template:
    metadata:
      labels:
        app: product-java
# Service
spec:
  selector:
    app: product
  ports:
    - port: 80
      targetPort: 8080
```

<details>
<summary>参考答案</summary>

Service 的 `selector` 是 `app: product`，而 Pod 的标签是 `app: product-java`，对不上，所以 Service 找不到任何 Pod，endpoints 是空的。把 Service 的 selector 改成 `app: product-java` 即可。

这类错误 `kubectl apply` 时不会报任何错，是 K8s 最常见的问题之一。范例的 `scripts/check_k8s.py --self-test` 就故意制造了这个错误，演示如何离线发现它。建议：标签复制粘贴，别手打；`targetPort` 用端口名（比如 `http`）而不是数字，容器改端口时只需要改一处。

</details>

**练习 4（动手）**：用范例代码做一次「不停机发布」验证：

1. 用 kind 或 minikube 部署范例；
2. 在一个终端里用循环不停地请求 `/api/products/1001`，记录每个请求的状态码和返回的 `version`；
3. 在另一个终端执行 `kubectl -n shop set env deployment/product-java APP_VERSION=1.1.0`；
4. 观察：有没有请求失败？`version` 是怎么从 1.0.0 过渡到 1.1.0 的？
5. 然后把 `10-product-java.yaml` 里的 `preStop` 删掉、`maxUnavailable` 改成 1，再发布一次，对比结果。

<details>
<summary>参考答案</summary>

第一次发布：所有请求都成功，`version` 会有一段时间 1.0.0 和 1.1.0 交替出现（新旧 Pod 同时在 Service 里），然后全部变成 1.1.0。

第二次发布：大概率会看到零星的失败请求。原因有两个：

- 没有 `preStop` 时，旧 Pod 收到 SIGTERM 立刻停止接收新连接，而 Service 的摘除还没有在所有节点生效，这段时间里打到旧 Pod 的请求会失败；
- `maxUnavailable: 1` 允许先停掉一个旧 Pod 再起新的，在只有 2 个副本时，有一段时间只剩 1 个 Pod 扛全部流量。

如果你用 `kubectl -n shop port-forward` 来访问，它固定连一个 Pod，那个 Pod 被删时 port-forward 会断开。要观察真实效果，请用 Ingress，或者在集群内起一个临时 Pod 循环访问 Service。

</details>

**练习 5（思考）**：你们是一个 4 人的创业团队，有一个单体 Java 应用和一个 Python 写的推荐服务，跑在 2 台云服务器上，日活 2 万。CTO 提议「我们上 K8s 吧，大厂都在用」。你怎么看？

<details>
<summary>参考答案</summary>

现阶段不建议自建 K8s，理由对照 4.9.10 节：

- 服务只有 2 个，机器只有 2 台，K8s 的自动扩缩、调度能力发挥不出来；
- 4 个人的团队，维护 K8s 集群（升级、网络、存储、权限、排障）的成本很高，会挤占做业务的时间；
- 日活 2 万，流量规模用不着弹性扩容。

建议的做法：

1. **先 Docker 化**：两个服务都写好 Dockerfile，探针、优雅停机、配置注入都按本节的规范做。这一步成本低，收益大，而且以后迁移到任何平台都用得上；
2. 用 **docker compose** 部署到云服务器，或者直接用 **Serverless 容器**（阿里云 SAE、Cloud Run），连机器都不用管；
3. 数据库用云厂商的托管服务；
4. 等服务拆到十个以上、有明显的弹性需求、团队有人专门负责基础设施时，再迁移到**云托管 K8s**。因为应用已经按容器规范改造过，迁移只是多写几个 yaml 文件。

</details>

---

**上一节**：[4.8 注册中心与配置中心：Nacos、Consul](./08-nacos-consul.md) ｜ **下一节**：[4.10 可观测性：Prometheus、Grafana、ELK](./10-observability.md)
