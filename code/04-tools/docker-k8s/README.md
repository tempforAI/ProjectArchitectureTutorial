# Docker 与 Kubernetes 范例：一个「为容器而生」的商品服务（Java / Python）

对应正文：[第 4 章 4.9 Docker 与 Kubernetes：从「能跑」到「能扩」](../../../chapters/04-tools/09-docker-kubernetes.md)

一个商品服务 `product-service`，Java 和 Python 各写一份，接口完全一样。业务代码很少，重点在「怎么让它适合在容器里跑」：

| 关注点 | 在哪里 | 说明 |
| --- | --- | --- |
| 多阶段构建，镜像小、不带编译工具 | `java/Dockerfile`、`python/Dockerfile` | 第一阶段编译或装依赖，第二阶段只拷产物 |
| 利用构建缓存，改代码重建只要几秒 | 同上 | 先拷 `pom.xml` / `requirements.txt` 装依赖，再拷源码 |
| 不用 root 运行 | 同上 | `useradd` + `USER app` |
| 配置不写死，全部来自环境变量 | `AppProperties.java`、`main.py` 顶部 | 同一个镜像跑所有环境 |
| 存活探针和就绪探针分开 | `/actuator/health/liveness`、`/actuator/health/readiness` | 预热中、手动下线时只有就绪探针失败 |
| 优雅停机 | `application.yml` 的 `server.shutdown`、uvicorn 的 `--timeout-graceful-shutdown` | 收到 SIGTERM 后把手上的请求做完再退出 |
| JVM 按容器内存定堆大小 | `java/Dockerfile` 的 `-XX:MaxRAMPercentage=75` | 避免被 OOMKilled |
| 单机多副本 | `docker-compose.yml` + `edge/nginx.conf` | `--scale product-java=3` |
| 集群部署、自动扩缩 | `k8s/` | Deployment、Service、ConfigMap、Secret、HPA、PDB、Ingress |
| 没有集群也能检查配置 | `scripts/check_k8s.py` | 检查标签、端口、引用是否对得上 |

## 目录

```
docker-k8s/
├── java/                     Spring Boot 3.5 + Actuator
│   ├── Dockerfile            多阶段构建 + 分层 jar
│   └── src/main/java/com/example/product/
│       ├── AppProperties.java     所有部署时才决定的配置
│       ├── TrafficSwitch.java     「能不能接客」开关，挂在就绪探针上
│       └── ProductController.java 商品接口、配置查看、烧 CPU 接口
├── python/                   FastAPI
│   ├── Dockerfile            多阶段构建 + 虚拟环境
│   └── app/main.py
├── edge/nginx.conf           compose 里的入口，支持副本扩缩后自动发现
├── docker-compose.yml        单机版
├── k8s/                      集群版，kubectl apply -k k8s/
└── scripts/
    ├── demo.py               看请求分布、压测触发 HPA（只用标准库）
    └── check_k8s.py          离线检查 k8s 配置
```

## 接口

| 接口 | 说明 |
| --- | --- |
| `GET /api/products/{id}` | 商品详情（`1001`、`1002`），返回里的 `served_by` 是主机名，在 K8s 里就是 Pod 名 |
| `GET /api/info` | 这个容器拿到的配置、看到的 CPU 和内存 |
| `GET /api/work?ms=200` | 故意烧 CPU，用来触发 HPA |
| `POST /admin/ready?value=false` | 手动让本实例暂停接客（就绪探针变 503），`value=true` 恢复 |
| `GET /actuator/health/liveness` | 存活探针 |
| `GET /actuator/health/readiness` | 就绪探针，启动后预热 `APP_WARMUP_SECONDS` 秒才返回 200 |

Python 版故意用了和 Spring Boot 一样的探针路径，这样 K8s 的 yaml 两种语言写法一模一样。

## 方式一：不用容器，直接在本机跑

```bash
# Java（需要 JDK 17、Maven）
cd java
mvn -q package -DskipTests
APP_PROMO_BANNER=双十一大促 java -jar target/product-service.jar        # 端口 8080

# Python（需要 Python 3.12）
cd python
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
APP_PROMO_BANNER=双十一大促 uvicorn app.main:app --port 8090
```

> 如果 Java 版返回的中文是乱码，说明你的终端没有用 UTF-8，执行 `export LANG=C.UTF-8` 后再启动。容器里的镜像已经设好了，不会有这个问题。

观察就绪探针的预热过程（刚启动的前几秒是 503）：

```bash
for i in 1 2 3 4 5 6 7; do curl -s -w ' %{http_code}\n' localhost:8080/actuator/health/readiness; sleep 0.7; done
```

实际输出：

```
{"status":"OUT_OF_SERVICE","components":{"readinessState":{"status":"UP"},"traffic":{"status":"OUT_OF_SERVICE","details":{"reason":"warming_up"}}}} 503
{"status":"OUT_OF_SERVICE", ... "reason":"warming_up"}}}} 503
{"status":"OUT_OF_SERVICE", ... "reason":"warming_up"}}}} 503
{"status":"OUT_OF_SERVICE", ... "reason":"warming_up"}}}} 503
{"status":"UP","components":{"readinessState":{"status":"UP"},"traffic":{"status":"UP"}}} 200
{"status":"UP","components":{"readinessState":{"status":"UP"},"traffic":{"status":"UP"}}} 200
{"status":"UP","components":{"readinessState":{"status":"UP"},"traffic":{"status":"UP"}}} 200
```

手动下线：就绪探针失败，存活探针仍然成功（所以 K8s 只会停止转流量，不会重启它）：

```bash
curl -X POST 'localhost:8080/admin/ready?value=false'
curl -s -w ' %{http_code}\n' localhost:8080/actuator/health/readiness
curl -s -w ' %{http_code}\n' localhost:8080/actuator/health/liveness
```

```
{"hostname":"vm","ready":false}
{"status":"OUT_OF_SERVICE","components":{"readinessState":{"status":"UP"},"traffic":{"status":"OUT_OF_SERVICE","details":{"reason":"manual_off"}}}} 503
{"status":"UP","components":{"livenessState":{"status":"UP"}}} 200
```

优雅停机：先发一个要跑 2 秒的请求，0.5 秒后给进程发 SIGTERM。正在处理的请求照样完成，新请求被拒绝：

```
new request during shutdown:  000        ← 新连接被拒绝
long request result:
{"served_by":"vm","checksum":893,"burned_ms":2000} 200     ← 老请求做完了才退出
```

Java 日志里能看到：

```
GracefulShutdown : Commencing graceful shutdown. Waiting for active requests to complete
GracefulShutdown : Graceful shutdown complete
```

「新请求被拒绝」正是 K8s 里要加 `preStop: sleep 5` 的原因：先等 Service 把这个 Pod 摘掉，再开始停机。

## 方式二：docker compose 单机运行

```bash
docker compose up -d --build
docker compose ps                                     # 等两个服务都显示 (healthy)
python scripts/demo.py http://localhost:8000/java
python scripts/demo.py http://localhost:8000/python
```

扩到 3 个副本，不用改任何配置：

```bash
docker compose up -d --scale product-java=3
python scripts/demo.py http://localhost:8000/java
```

实际输出：

```
[1] 这个容器拿到的配置：GET http://localhost:8000/java/api/info
    200 {"hostname": "3666caecb134", "version": "1.0.0", "lang": "java", "promo_banner": "双十一大促", "low_stock_threshold": 10, "db_password_set": true, "cpus": 1, "max_heap_mb": 371}

[2] 连续请求 12 次商品详情，看看落在哪些副本上
    db666eb488e2                             5 次
    3666caecb134                             5 次
    f505304ec468                             2 次
    共 3 个副本在接客
```

注意 `/api/info` 里的两个数：

- `cpus: 1`、`max_heap_mb: 371`：compose 给 Java 容器限制了 1 核、512M 内存，JVM 正确识别了这个限制，堆最多用 512M 的 75% 左右；
- Python 版的 `cpus` 显示的是宿主机的核数（比如 4），因为 CPU 限额是按时间片算的，Python 看不出来。所以 Python 服务开几个 worker 要按 limits 自己算。

其他实测结果：

- 镜像以 `app` 用户运行（`docker exec ... id` 显示 `uid=999(app)`），1 号进程就是 `java` / `uvicorn`；
- `docker stop` 两个容器只用了约 2.7 秒（不是默认超时 10 秒），说明 SIGTERM 确实送到了应用，正在跑的 2 秒请求都返回了 200；
- Java 版最终镜像约 131MB（压缩后的内容大小），Python 版约 60MB。

想看到「改代码后重建只要几秒」：随便改一行 `main.py`，再执行 `docker compose build product-python`，装依赖那一步会显示 `CACHED`。

## 方式三：Kubernetes（kind 或 minikube）

### 1. 准备一个本地集群

二选一：

```bash
# kind：用 Docker 容器模拟 K8s 节点，最轻量
kind create cluster --name shop

# minikube：功能更全，自带很多插件
minikube start
```

### 2. 把镜像放进集群

本地构建的镜像，集群里是看不到的（集群节点有自己的镜像仓库），需要导入一下：

```bash
docker compose build                       # 构建 shop/product-java:1.0.0 和 shop/product-python:1.0.0

kind load docker-image shop/product-java:1.0.0 shop/product-python:1.0.0 --name shop
# 或者
minikube image load shop/product-java:1.0.0
minikube image load shop/product-python:1.0.0
```

真实项目里镜像会推到镜像仓库（Harbor、阿里云 ACR、Docker Hub 等），K8s 从仓库拉，就不需要这一步了。

### 3. 部署

```bash
kubectl apply -k k8s/
kubectl -n shop get pods -w        # 看着 Pod 从 0/1 变成 1/1（READY 那一列就是就绪探针的结果）
```

### 4. 访问

最简单的方式，端口转发：

```bash
kubectl -n shop port-forward svc/product-java 8080:80
python scripts/demo.py http://localhost:8080
```

> port-forward 会固定连到一个 Pod 上，所以 `served_by` 只会出现一个名字。想看到负载均衡效果，用 Ingress 或者在集群里起一个临时 Pod 去访问：
> `kubectl -n shop run tmp --rm -it --image=curlimages/curl -- sh -c 'for i in $(seq 6); do curl -s product-java/api/products/1001; echo; done'`

用 Ingress（需要先装 ingress-nginx，minikube 执行 `minikube addons enable ingress`，kind 参考 kind 官方文档的 Ingress 一节），并在 `/etc/hosts` 里加：

```
127.0.0.1 java.shop.local python.shop.local
```

### 5. 体验几件 K8s 才能做到的事

```bash
# 自愈：删掉一个 Pod，Deployment 立刻补一个新的
kubectl -n shop delete pod -l app=product-java --wait=false
kubectl -n shop get pods -w

# 滚动更新：换一个版本号，观察新旧 Pod 交替，过程中服务不中断
kubectl -n shop set env deployment/product-java APP_VERSION=1.1.0
kubectl -n shop rollout status deployment/product-java

# 一键回滚
kubectl -n shop rollout undo deployment/product-java

# 改了 ConfigMap 之后让它生效（环境变量方式注入，需要重启 Pod）
kubectl -n shop edit configmap product-config
kubectl -n shop rollout restart deployment/product-java
```

### 6. 自动扩缩（HPA）

HPA 需要 metrics-server 提供 CPU 数据。minikube 执行 `minikube addons enable metrics-server`；kind 需要手动安装 metrics-server，并给它加上 `--kubelet-insecure-tls` 参数（kind 的节点证书是自签名的），具体做法见 metrics-server 项目主页。

```bash
kubectl -n shop get hpa             # TARGETS 一列能显示出百分比，说明 metrics-server 正常
# 终端 1：持续压测 3 分钟
python scripts/demo.py http://java.shop.local --load 180
# 终端 2：看副本数变化
kubectl -n shop get hpa -w
```

压测时 CPU 使用率超过 60%，副本数会从 2 往上涨；停止压测后，大约 5 分钟后才开始慢慢缩回 2 个（`30-hpa.yaml` 里 `scaleDown` 的配置，避免来回抖动）。

## 没有集群？先离线检查一遍

本仓库的测试环境里没有 K8s 集群，`k8s/` 下的配置是用下面两种方式离线检查的，你也可以在提交前这样检查：

```bash
pip install -r scripts/requirements.txt

# 1）按 K8s 官方的 JSON Schema 检查字段名、类型（strict 模式下写错一个字段名都会报错）
kubernetes-validate --strict k8s/0*.yaml k8s/1*.yaml k8s/2*.yaml k8s/3*.yaml k8s/4*.yaml k8s/5*.yaml

# 2）检查文件之间是否对得上：标签、端口、引用的 ConfigMap、HPA 的前提条件等
python scripts/check_k8s.py
python scripts/check_k8s.py --self-test     # 故意改坏几处，确认检查脚本真能发现问题
```

实际输出（节选）：

```
INFO 10-product-java.yaml passed for resource deployment/product-java against version 1.37
INFO 10-product-java.yaml passed for resource service/product-java against version 1.37
INFO 30-hpa.yaml passed for resource horizontalpodautoscaler/product-java against version 1.37
...（12 个资源全部 passed，用 -k 1.30.0 检查也全部通过）
```

```
【3】Service
  ✔ product-java: selector {'app': 'product-java'} 至少匹配到一个 Deployment 的 Pod
  ✔ product-java: targetPort http 对应 Pod 里真实存在的端口
【4】HPA
  ✔ product-java: 目标容器都写了 requests.cpu（否则 HPA 算不出使用率）
...
全部通过
```

```
===== 自测：故意改坏 3 处 =====
  ✘ product-python/app: 镜像 shop/product-python:latest 写了明确的版本号
  ✘ product-python/app: 设置了 resources.requests.cpu
  ✘ product-java: selector {'app': 'product'} 至少匹配到一个 Deployment 的 Pod
  ✘ product-java: targetPort http 对应 Pod 里真实存在的端口
  ✘ product-python: 目标容器都写了 requests.cpu（否则 HPA 算不出使用率）
自测发现 5 个问题（期望至少 3 个）
```

有集群时还可以用 `kubectl apply -k k8s/ --dry-run=server`，让集群帮你检查但不真正创建。

## 关于构建镜像时的网络

`Dockerfile` 第一阶段要从 Maven 中央仓库、PyPI 下载依赖。如果你在公司内网，可能需要配置镜像源：

- Maven：在 `java/` 下放一个 `settings.xml` 指定镜像，`RUN mvn -s settings.xml ...`；
- pip：`RUN pip install -i https://你的镜像源/simple -r requirements.txt`。

本仓库的测试环境构建时无法直接访问外网，所以测试时把「下载依赖」这一步换成了拷贝本机提前准备好的 jar 和 wheel 包，第二阶段（运行阶段）与仓库里的 Dockerfile 完全一致。

## 清理

```bash
docker compose down
kubectl delete -k k8s/          # 或者直接删掉整个集群：kind delete cluster --name shop
```
