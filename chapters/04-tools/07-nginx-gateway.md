# 4.7 Nginx 与 API 网关（Spring Cloud Gateway / Kong）

> 📺 配套视频：[videos/ch04-07-nginx-gateway.mp4](../../videos/ch04-07-nginx-gateway.mp4) ｜ 💻 代码：[code/04-tools/gateway](../../code/04-tools/gateway/)

学完这一节，你应该能回答：

1. 反向代理、负载均衡是什么？Nginx 到底帮你干了哪些活？
2. API 网关是什么？有了 Nginx 为什么还要网关？
3. **云厂商的负载均衡器（SLB）、Nginx、API 网关，三者怎么分工？** 一个请求从用户手机到你的代码，中间经过了谁？
4. 什么时候该引入网关，什么时候一个 Nginx 就够了？
5. 鉴权、限流应该放在哪一层？
6. Spring Cloud Gateway、Kong、APISIX、Envoy 这些网关怎么选？

---

## 4.7.1 一句话认识：餐厅门口的三道关

还是用开餐厅来比方。你的小面馆已经变成了一家**分区经营的大餐厅**：一楼是快餐区，二楼是包间区，后面还有外卖窗口。每天几千个客人涌进来，门口如果没人管，一定乱套。

于是门口站了三拨人：

| 餐厅里的角色 | 他干什么 | 对应软件里的 |
| --- | --- | --- |
| **商场的大门和保安** | 商场有好几个入口，保安把人流分散到各个入口；哪个入口堵住了就引导到别的入口 | **云负载均衡器（SLB / ALB / CLB）**，以及更前面的 DNS、CDN |
| **门迎** | 站在餐厅门口。来拿菜单的直接递一份（不用进店）；来吃饭的，看看哪个入口人少就带过去；门口挤爆了就让一部分人先等等 | **Nginx**：静态文件、反向代理、负载均衡、按 IP 粗限流 |
| **前台领位** | 核对你有没有预约（鉴权），是会员还是普通客人；按你点的服务把你领到对应区域（路由）；同一个人十分钟内来了二十次，就请他慢一点（按用户限流）；每桌发一个号码牌（请求编号） | **API 网关**：Spring Cloud Gateway、Kong、APISIX |
| **各个档口的厨师** | 只管做菜，不用操心客人是谁、有没有预约 | **后端微服务**：商品服务、订单服务…… |

记住这张表，这一节剩下的内容都是在把它展开。

一句话总结：**Nginx 是「门迎」，擅长又快又稳地把人分出去；API 网关是「前台」，擅长理解业务规则（你是谁、你要去哪、你能去几次）。**

---

## 4.7.2 先搞懂两个词：反向代理、负载均衡

### 反向代理：替服务器「接客」的人

「代理」就是替别人办事的人。分两种：

| | 正向代理 | 反向代理 |
| --- | --- | --- |
| 替谁办事 | 替**客户端**（用户）办事 | 替**服务端**（你的服务器）办事 |
| 谁知道它的存在 | 用户知道（自己配置的） | 用户不知道，以为自己直接访问的就是网站 |
| 生活比喻 | 你托朋友帮你去排队买奶茶 | 奶茶店的点单员，你只跟他说话，不知道后面有几个人在做奶茶 |
| 例子 | 公司上网用的代理、科学上网工具 | Nginx、API 网关、云负载均衡器 |

所以，**Nginx 和 API 网关都是反向代理**。用户访问 `shop.com`，其实是在和反向代理说话，反向代理再把请求转给后面真正干活的程序，拿到结果后再交还给用户。

为什么不让用户直接访问你的程序？因为中间多了一个人，就能多做很多事：

- **藏起后端**：后端有几台、在哪、什么语言写的，用户都看不到，也打不到。
- **统一处理**：HTTPS 加解密、压缩、日志、限流，在这一处做一次就够了，不用每个程序都写一遍。
- **随时换人**：后端加机器、减机器、发新版本，用户完全无感。

### 负载均衡：把活儿分给多个人

一个程序扛不住了，就多跑几份（叫「多个实例」）。但用户只认一个地址，谁来决定这次请求给哪一份处理？这就是**负载均衡（Load Balancing）**：把请求合理地分摊到多个实例上。

常见的分法（叫「负载均衡算法」）：

| 算法 | 怎么分 | 比喻 | 适合 |
| --- | --- | --- | --- |
| **轮询**（Round Robin） | 第 1 个给 A，第 2 个给 B，第 3 个再给 A…… | 门迎轮流把客人带到每个服务员那里 | 实例配置一样，请求耗时差不多。**默认选它** |
| **加权轮询** | 机器好的多分点，比如 A:B = 3:1 | 老师傅多接几桌，新人少接几桌 | 实例配置不一样；新版本灰度时只给少量流量 |
| **最少连接**（Least Connections） | 谁手上正在处理的请求最少就给谁 | 哪个服务员最闲就找谁 | 请求耗时差别大（有的 10 毫秒，有的 5 秒） |
| **IP 哈希 / 一致性哈希** | 同一个用户（或同一个 key）总是分给同一个实例 | 老顾客总找同一个服务员 | 实例上有本地缓存、有会话状态，希望「粘」在同一台 |

> 小提醒：如果你的程序需要「同一个用户总落到同一台」才能正常工作（比如把登录状态存在了程序内存里），这通常说明程序是「有状态」的。更好的做法是把状态放到 Redis（4.1 节），让程序变成无状态，然后随便用轮询。

### 健康检查：别把客人带到已经下班的服务员那里

负载均衡器还得知道哪个实例**活着**。两种方式：

- **主动健康检查**：每隔几秒去访问一下实例的 `/health` 接口，连续失败几次就把它踢出名单，恢复了再加回来。云负载均衡器、Kubernetes、注册中心都这么做。
- **被动健康检查**：不主动问，而是看真实请求的结果。转发给某个实例连续失败了几次，就暂时不给它分了。开源版 Nginx 只支持这种（`max_fails` 和 `fail_timeout`）。

### 四层和七层：看信封，还是拆开看信

你会经常听到「四层负载均衡」「七层负载均衡」，这里的「层」指网络协议的层次：

| | 四层（L4，传输层） | 七层（L7，应用层） |
| --- | --- | --- |
| 看什么 | 只看 IP 和端口（只看信封上的地址） | 能看懂 HTTP：路径、请求头、Cookie（拆开看信的内容） |
| 能做什么 | 按连接转发，速度极快 | 按路径路由、改请求头、鉴权、限流、重写 URL |
| 例子 | LVS、云厂商的 NLB / 四层 CLB | Nginx、API 网关、云厂商的 ALB / 七层 SLB |

一个直观的结论：**越靠外层的越「粗」越快（四层），越靠里层的越「细」越懂业务（七层，而且网关比 Nginx 更懂业务）**。

---

## 4.7.3 Nginx：又快又稳的「门迎」

**Nginx**（读作 engine-x）是一个用 C 语言写的高性能 Web 服务器和反向代理。它在全世界的网站入口里占比极高，单机轻松处理几万并发连接，内存占用只有几十 MB。

它快的原因和 Redis 有点像：用少量工作进程 + 事件驱动（I/O 多路复用）处理海量连接，一个进程能同时照看成千上万个连接，不用为每个连接开一个线程。

### Nginx 能做的事

| 功能 | 说明 | 本节配置里对应的写法 |
| --- | --- | --- |
| **静态文件服务** | 直接返回 HTML、图片、JS、CSS，比任何 Java/Python 程序都快 | `location / { root ...; }` |
| **反向代理** | 把请求转给后面的程序 | `proxy_pass` |
| **负载均衡** | 在多个后端之间分请求，支持轮询、加权、最少连接、IP 哈希 | `upstream { server ...; }` |
| **失败转移** | 某个后端连不上，自动换下一个 | `max_fails`、`proxy_next_upstream` |
| **HTTPS 终止** | 在 Nginx 这里解密 HTTPS，后面走内网 HTTP，程序不用管证书 | `listen 443 ssl; ssl_certificate ...` |
| **限流** | 按 IP 限制请求速度、限制并发连接数 | `limit_req_zone`、`limit_conn` |
| **压缩、缓存** | gzip 压缩响应；把后端的响应缓存一段时间 | `gzip on`、`proxy_cache` |
| **访问日志** | 记录每个请求的来源、耗时、转给了谁 | `log_format`、`access_log` |

### 逐段读懂一份 Nginx 配置

下面是本节范例里的 [nginx.conf](../../code/04-tools/gateway/nginx/nginx.conf)，删掉了部分注释。Nginx 的配置是一层套一层的「块」：`http` 块里有 `upstream`（上游，也就是后端名单）和 `server`（一个站点），`server` 里有多个 `location`（按路径分别处理）。

```nginx
http {
    # ① 按 IP 限流：每个 IP 每秒 10 个请求，状态存在 10MB 共享内存里
    limit_req_zone $binary_remote_addr zone=per_ip:10m rate=10r/s;
    limit_req_status 429;

    # ② 上游：后端名单。默认轮询
    upstream gateway_cluster {
        zone gateway_cluster 64k;                                   # 所有 worker 进程共享轮询位置和失败计数
        server java-gateway:8080   max_fails=2 fail_timeout=10s;   # 10 秒内失败 2 次，就暂停分给它 10 秒
        server python-gateway:8090 max_fails=2 fail_timeout=10s;
        keepalive 32;                                               # 和上游保持长连接
    }

    server {
        listen 80;

        # ③ 静态文件：Nginx 自己回答
        location / {
            root  /usr/share/nginx/html;
        }

        # ④ 接口：转给网关集群
        location /api/ {
            limit_req zone=per_ip burst=20 nodelay;      # 允许瞬间多来 20 个，再多就 429
            proxy_pass http://gateway_cluster;
            proxy_set_header X-Real-IP       $remote_addr;                 # 真实客户端 IP
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;   # 经过的每一跳都追加
            proxy_connect_timeout 2s;
            proxy_read_timeout    5s;
            proxy_next_upstream error timeout http_502 http_503;           # 连不上就换下一个
            proxy_next_upstream_tries 2;
        }
    }
}
```

几个新手最容易踩的点：

1. **`proxy_pass` 结尾有没有 `/`，意思完全不同**。`proxy_pass http://up;` 会把 `/api/x` 原样转发成 `/api/x`；`proxy_pass http://up/;` 会把 `location` 匹配的前缀 `/api/` 替换掉，变成 `/x`。范例里故意不带 `/`，把「去掉前缀」这件事交给网关做。
2. **一定要传 `X-Real-IP` 和 `X-Forwarded-For`**。否则后端看到的客户端 IP 全是 Nginx 自己的地址，按 IP 限流、风控、日志统统失效。
3. **`proxy_next_upstream` 默认对 POST 不重试**。因为 POST 通常不是幂等的（重复执行会多下一单），这是故意的保护，不要随便打开。
4. **超时要设**。默认读超时是 60 秒，一个卡死的后端会让大量连接挂在 Nginx 上。

### Nginx 的边界：它不擅长什么

Nginx 的配置是**静态的**：改了配置要 reload；它不知道「用户是谁」；要写复杂的业务规则（查一下 Redis 里这个 token 是否有效、按用户等级限流、把三个接口的结果合并），开源版 Nginx 就力不从心了。

这时有两条路：

- 在 Nginx 里嵌入 Lua 脚本，也就是 **OpenResty**（Nginx + LuaJIT）。Kong 和 APISIX 就是在 OpenResty 之上做出来的网关。
- 在 Nginx 后面再放一层专门的 **API 网关**。

---

## 4.7.4 API 网关：懂业务的「前台」

### 没有网关的时候，会发生什么

假设你的电商系统拆成了商品、订单、支付、用户四个服务，每个服务都有对外的接口。没有网关时，前端 App 要分别记住四个地址，而且：

```
App ──→ 商品服务（自己校验 token、自己限流、自己记日志、自己处理跨域）
App ──→ 订单服务（自己校验 token、自己限流、自己记日志、自己处理跨域）
App ──→ 支付服务（自己校验 token、自己限流、自己记日志、自己处理跨域）
App ──→ 用户服务（自己校验 token、自己限流、自己记日志、自己处理跨域）
```

问题一大堆：

- **重复劳动**：同一套鉴权代码写四遍，Java 服务写一遍、Python 服务再写一遍。
- **规则不一致**：订单服务升级了 token 校验，支付服务忘了升级，出现安全漏洞。
- **后端全暴露**：四个服务都要能被外网访问，攻击面大。
- **前端很痛苦**：服务拆分、合并、改地址，App 都要发版。

有了网关之后：

```
App ──→ API 网关（统一：鉴权、限流、路由、日志、跨域）──→ 商品 / 订单 / 支付 / 用户服务
```

后端服务只管业务，网关把所有「横切」的事一次做完。所谓**横切关注点**，就是每个服务都要做、但又和具体业务无关的事。

### API 网关的常见功能

| 功能 | 一句话 | 例子 |
| --- | --- | --- |
| **路由** | 按路径、请求头、参数等决定转给哪个服务 | `/api/orders/**` → 订单服务 |
| **鉴权** | 校验 token / JWT，把「用户是谁」传给后端 | `Authorization: Bearer xxx` → `X-User-Id: 1001` |
| **限流** | 按用户、按接口、按 App 限制调用频率 | 每个用户每秒最多 2 次下单 |
| **负载均衡** | 在服务的多个实例间分请求，配合注册中心自动发现实例 | `lb://order-service` |
| **熔断降级** | 后端扛不住时快速失败或返回兜底数据，防止雪崩 | 推荐服务挂了，返回默认推荐 |
| **重试、超时** | 统一设置下游超时，幂等请求失败自动换实例重试 | GET 请求重试 1 次 |
| **灰度发布** | 按比例或按用户把流量分给新版本 | 5% 的用户先用新版订单服务 |
| **协议转换** | 外部 HTTP/JSON，内部 gRPC / Dubbo | App 调 HTTP，网关转 gRPC |
| **请求改写** | 加减请求头、改路径、改参数 | 去掉 `/api` 前缀，加 `X-Request-Id` |
| **可观测** | 统一的访问日志、指标、链路追踪编号 | 每个请求一个编号，出问题能串起来查 |
| **跨域、安全** | 统一处理 CORS、IP 黑白名单、防重放 | 只允许自家域名的网页调用 |

### 网关的核心模型：路由 + 断言 + 过滤器

几乎所有网关的设计都一样，用 Spring Cloud Gateway 的术语说就是三个概念：

| 概念 | 意思 | 比喻 |
| --- | --- | --- |
| **路由（Route）** | 一条转发规则：满足什么条件 → 转给谁 → 中间做哪些处理 | 前台的一条接待规则 |
| **断言（Predicate）** | 判断一个请求是否匹配这条路由的条件，如路径、方法、请求头、时间 | 「订了包间的客人」 |
| **过滤器（Filter）** | 转发前后对请求、响应做的处理，按顺序排成一条链 | 「核对预约 → 发号码牌 → 领去二楼」 |

一个请求在网关里的旅程：

```
请求进来
  → 全局过滤器（对所有路由生效：请求编号、访问日志）
  → 按断言找到匹配的路由（没有匹配的 → 404）
  → 这条路由自己的过滤器链（鉴权 → 去掉前缀 → 限流 → ……）
      任何一个过滤器都可以「短路」：比如鉴权失败直接返回 401，后面的都不执行了
  → 负载均衡选一个实例，转发
  → 响应原路返回，过滤器还可以改响应（加响应头等）
```

过滤器链这个设计，就是第 3 章会讲的「责任链模式」在网关里的应用。

---

## 4.7.5 SLB、Nginx、API 网关：到底谁干什么

这是新手最容易糊涂的地方：三个东西都能「转发请求」「做负载均衡」，那到底要几个？谁做什么？

### 一个请求的完整旅程

以用户在 App 里下单为例，一个典型的中大型系统是这样的：

```mermaid
flowchart LR
    U[用户 App / 浏览器] -->|1 DNS 解析<br/>shop.com → 公网 IP| SLB
    U -.->|图片、JS 等静态资源| CDN[CDN 就近节点]
    SLB[云负载均衡器 SLB/ALB<br/>HTTPS 证书、跨机器分流<br/>跨可用区容灾] -->|2| N1[Nginx 实例 1]
    SLB --> N2[Nginx 实例 2]
    N1 -->|3 /api/ 交给网关| G1[API 网关实例 1]
    N1 --> G2[API 网关实例 2]
    N2 --> G1
    N2 --> G2
    G1 -->|4 鉴权、限流后<br/>按服务名路由| O[订单服务 × 3]
    G1 --> P[商品服务 × 5]
    G2 --> O
    G2 --> P
```

| 环节 | 谁 | 它负责 | 它不管 |
| --- | --- | --- | --- |
| 1 | **DNS / CDN** | 把域名解析成地址；静态资源（图片、视频、JS）从离用户最近的节点返回 | 接口请求 |
| 2 | **云负载均衡器（SLB / ALB / CLB / ELB）** | 公网入口、HTTPS 证书、在多台 Nginx（或多台网关）之间分流、健康检查、跨可用区容灾、抗 DDoS | 不懂业务 |
| 3 | **Nginx** | 静态文件、反向代理、按 IP 粗限流、请求大小限制、压缩、访问日志，把 `/api/` 转给网关 | 不知道用户是谁 |
| 4 | **API 网关** | 按服务路由、鉴权、按用户/接口限流、熔断、灰度、请求编号、实例级负载均衡 | 不做具体业务 |
| 5 | **服务** | 业务逻辑 | 不再重复鉴权、限流 |

**分工原则**：越往外越通用、越快、越不懂业务；越往里越懂业务。每一层只做自己最擅长的事。

### 「我是不是三个都要」：不是

上面是**完整形态**，大多数系统用不了这么多层。真实世界里常见的组合：

| 阶段 | 入口层组合 | 说明 |
| --- | --- | --- |
| 单体、一台机器 | **Nginx → 应用** | 最经典。Nginx 管静态文件和 HTTPS，应用只管业务 |
| 单体、多台机器 | **云 SLB → 多台应用**，或 **Nginx → 多台应用** | 负载均衡器做分流，应用无状态 |
| 少量服务（3 到 5 个） | **SLB / Nginx → 各服务**，鉴权用一个共享库 | 服务少时，网关的收益还不明显 |
| 微服务（5 个以上），多团队 | **SLB → Nginx → API 网关 → 服务** 或 **SLB → API 网关 → 服务** | 网关统一鉴权、限流、路由，Nginx 可以省略 |
| 跑在 Kubernetes 上 | **云 SLB → Ingress Controller（如 ingress-nginx） → 网关 / 服务** | Ingress 就是「Kubernetes 版的 Nginx 入口」，4.9 节会讲 |
| 对外开放 API（给第三方调用） | **云 API 网关 / Kong / APISIX** | 需要 App Key 管理、计费、调用配额、开发者门户 |

很多公司会**省掉其中一层**：

- 网关前面直接挂云 SLB，不要 Nginx。静态文件交给 CDN 和对象存储（OSS / S3），HTTPS 交给 SLB，Nginx 就没活干了。
- 没有网关，用 Nginx + 一个统一的鉴权库。服务少、团队小的时候完全够用。
- 用 Kong / APISIX 一个顶两个：它们本身就是基于 Nginx 的，既能当 Nginx 用，又能当网关用。

### 三者对比

| | 云负载均衡器（SLB/ALB） | Nginx | API 网关 |
| --- | --- | --- | --- |
| 本质 | 云厂商托管的四层/七层负载均衡 | 高性能 Web 服务器 + 反向代理 | 懂业务规则的七层反向代理 |
| 性能 | 极高，厂商负责扩容 | 极高（C 语言，事件驱动） | 高（Java 网关单机每秒几千到上万请求） |
| 配置方式 | 控制台 / API | 配置文件，改完 reload | 配置 + 代码，可以动态更新（配合配置中心） |
| 懂「用户是谁」吗 | 不懂 | 基本不懂（要靠 Lua 扩展） | 懂，这是它的主要价值 |
| 运维成本 | 低（托管） | 中 | 中到高（又一个要部署、监控、扩容的服务） |
| 典型位置 | 最外层，公网入口 | 第二层 | 服务前的最后一层 |

---

## 4.7.6 什么时候该引入网关，什么时候别引入

### 该引入 API 网关的信号

| 信号 | 例子 | 网关怎么帮你 |
| --- | --- | --- |
| **服务多了，前端要记很多地址** | 拆成了 6 个服务，App 里写死了 6 个域名 | 一个入口地址，按路径路由 |
| **同一套鉴权写了好几遍** | Java 服务、Python 服务、Go 服务各有一套 token 校验 | 鉴权收口到网关，后端只认 `X-User-Id` |
| **需要按用户、按接口限流** | 下单接口每个用户每秒最多 2 次；免费用户每天 1000 次调用 | 网关的限流过滤器，配合 Redis |
| **要做灰度发布、A/B 测试** | 新版订单服务先给 5% 的用户 | 网关按权重或按用户路由 |
| **对外开放 API** | 给商家、第三方开发者提供接口 | App Key、签名校验、配额、计费（Kong / 云 API 网关） |
| **内外协议不一致** | 内部用 gRPC / Dubbo，外部要 HTTP | 网关做协议转换 |

### 先别急着上网关的情况

| 情况 | 为什么 | 怎么办 |
| --- | --- | --- |
| **单体应用** | 只有一个后端，网关没东西可路由，鉴权在应用里做就行 | Nginx（或云 SLB）+ 单体 |
| **只有两三个服务，团队很小** | 多一个网关就多一个要部署、监控、扩容、排查的组件，而且它在所有请求的必经之路上 | Nginx 按路径转发 + 一个共享的鉴权库 |
| **想把业务逻辑塞进网关** | 网关不是写业务的地方，什么都往里塞，它会变成一个新的大单体，而且一出问题全站挂 | 业务逻辑留在服务里；聚合接口用 BFF（Backend For Frontend，给前端专门写的聚合服务） |
| **团队没人能维护** | 网关挂了等于全站挂 | 用云厂商托管的 API 网关，或者先不引入 |

### 一张决策图

```mermaid
flowchart TD
    A[要对外提供 HTTP 服务] --> B{后端有几个服务？}
    B -- 1 个单体 --> C{有静态文件 / HTTPS / 多实例？}
    C -- 是 --> D[Nginx 或 云 SLB + 单体<br/>鉴权写在应用里]
    C -- 否 --> E[应用直接对外<br/>开发测试阶段]
    B -- 2 到 4 个 --> F{鉴权、限流规则复杂？<br/>多种语言？}
    F -- 否 --> G[Nginx 按路径转发<br/>+ 共享鉴权库]
    F -- 是 --> H[引入 API 网关]
    B -- 5 个以上 --> H
    H --> I{技术栈？}
    I -- Java / Spring Cloud --> J[Spring Cloud Gateway]
    I -- 多语言 / 要插件生态 --> K[Kong / APISIX]
    I -- Kubernetes + 服务网格 --> L[Envoy / Istio Gateway]
    I -- 对外开放 API、不想运维 --> M[云厂商 API 网关]
    H --> N[前面放云 SLB<br/>静态资源走 CDN<br/>Nginx 视情况保留]
```

---

## 4.7.7 完整例子：给电商系统搭一个入口层

现在把前面讲的全部串起来，做一个能跑的例子。代码在 [code/04-tools/gateway](../../code/04-tools/gateway/)，`docker compose up --build` 一条命令启动。

### 第 0 步：需求

我们的电商系统拆出了两个服务：

- **商品服务**：看商品详情，谁都能看，访问量大，部署了 **2 个实例**。
- **订单服务**：下单、查订单，**必须登录**；为了防止脚本刷单，**每个用户每秒最多 2 次**，允许短时间连点 4 次。

另外：

- 首页是静态页面。
- 要能抗住一个后端实例、甚至一个网关实例挂掉。
- 出了问题要能查到某一个请求走过的路。

### 第 1 步：分工

按 4.7.5 节的原则，把每件事放到最合适的那一层：

| 需求 | 放在哪 | 为什么 |
| --- | --- | --- |
| 静态首页 | Nginx | Nginx 最快，不用打扰后端 |
| 网关有两个实例，要在它们之间分流、失败转移 | Nginx | 这是 Nginx 的老本行 |
| 挡住明显的刷接口（同一个 IP 每秒几十次） | Nginx | 按 IP 粗限流，越早挡住越省资源 |
| `/api/products/**` → 商品服务，`/api/orders/**` → 订单服务 | 网关 | 按服务路由是网关的本职 |
| 商品服务 2 个实例之间分流，某个实例挂了换一个 | 网关 | 网关知道服务名和实例列表（下一节换成注册中心） |
| 下单必须登录，订单服务要知道是谁在下单 | 网关 | 鉴权收口 |
| 每个用户每秒 2 次 | 网关 + Redis | 要知道「用户是谁」，Nginx 做不到；多个网关实例要共享计数，所以放 Redis |
| 请求编号 | 网关 | 网关是所有服务请求的必经之路 |

架构图：

```
curl / 浏览器
  → Nginx :8000
      ├─ /            → 静态首页
      └─ /api/        → 网关集群（轮询，失败转移）
                         ├─ Java 版：Spring Cloud Gateway :8080
                         └─ Python 版：手写简易网关     :8090
                              ├─ /api/products/** → 商品服务 product-1 / product-2
                              └─ /api/orders/**   → 鉴权 → 限流 → 订单服务 order-1
                                                        ↑
                                                      Redis（共享令牌桶）
```

> 为了让你对比两种语言，网关集群里放了一个 Java 版、一个 Python 版，功能完全一样。真实项目里会是同一个网关程序跑多份。

### 第 2 步：Spring Cloud Gateway 的路由配置

Spring Cloud Gateway 的路由几乎全靠配置文件写，这也是它的特点：**配置为主，代码为辅**。

[application.yml](../../code/04-tools/gateway/java/src/main/resources/application.yml)（节选）：

```yaml
spring:
  cloud:
    discovery:
      client:
        simple:                      # 先把实例地址写死，4.8 节换成注册中心
          instances:
            product-service:
              - uri: http://product-1:9000
              - uri: http://product-2:9000
            order-service:
              - uri: http://order-1:9000
    gateway:
      server:
        webflux:
          httpclient:
            connect-timeout: 1000    # 连下游最多等 1 秒
            response-timeout: 3s     # 等下游响应最多 3 秒
          routes:
            - id: product-route
              uri: lb://product-service          # lb:// = 按服务名负载均衡（默认轮询）
              predicates:
                - Path=/api/products/**          # 断言：路径匹配
              filters:
                - StripPrefix=1                  # /api/products/1 → /products/1
                - name: Retry                    # GET 失败了换一个实例再试一次
                  args: { retries: 1, methods: GET }
            - id: order-route
              uri: lb://order-service
              predicates:
                - Path=/api/orders/**
              filters:
                - Auth                           # 我们自己写的鉴权过滤器
                - StripPrefix=1
                - name: RequestRateLimiter       # 内置限流：令牌桶 + Redis
                  args:
                    redis-rate-limiter.replenishRate: 2    # 每秒补 2 个令牌
                    redis-rate-limiter.burstCapacity: 4    # 桶最多 4 个
                    key-resolver: "#{@userKeyResolver}"    # 按用户限
```

读这份配置，你就能看懂两条路由各自做了什么。注意过滤器的**顺序**：订单路由里 `Auth` 排在 `RequestRateLimiter` 前面，因为限流要按用户限，得先知道用户是谁。

> 版本提醒：Spring Cloud 2025.0（对应 Spring Boot 3.5）把网关的依赖改名为 `spring-cloud-starter-gateway-server-webflux`，配置前缀改为 `spring.cloud.gateway.server.webflux`。网上的老教程写的是 `spring-cloud-starter-gateway` 和 `spring.cloud.gateway.routes`，旧写法目前还能用，但会有过期提示。

### 第 3 步：自定义鉴权过滤器

配置写不出「校验 token」这种逻辑，需要写一个过滤器。Spring Cloud Gateway 的约定是：类名叫 `XxxGatewayFilterFactory`，配置里就写 `Xxx`。

[AuthGatewayFilterFactory.java](../../code/04-tools/gateway/java/src/main/java/com/example/gateway/AuthGatewayFilterFactory.java)（节选）：

```java
@Override
public GatewayFilter apply(Object config) {
    return (exchange, chain) -> {
        String header = exchange.getRequest().getHeaders().getFirst(HttpHeaders.AUTHORIZATION);
        String token = (header != null && header.startsWith("Bearer ")) ? header.substring(7) : null;
        String userId = token == null ? null : DemoTokens.TOKEN_TO_USER.get(token);
        if (userId == null) {
            return reject(exchange, "未登录或 token 无效");      // ① 短路：直接 401，请求到不了后端
        }
        ServerHttpRequest mutated = exchange.getRequest().mutate()
                .headers(h -> {
                    h.remove(HttpHeaders.AUTHORIZATION);      // ② 后端不需要原始 token
                    h.set("X-User-Id", userId);               // ③ 覆盖客户端可能伪造的值
                })
                .build();
        return chain.filter(exchange.mutate().request(mutated).build());   // ④ 交给下一个过滤器
    };
}
```

四个要点：

1. **短路**：校验失败时不调用 `chain.filter`，请求就停在网关了。订单服务根本收不到这个请求。
2. **去掉 `Authorization`**：后端不需要原始 token，少传一次就少一次泄露的机会。
3. **覆盖 `X-User-Id`**：客户端完全可以自己在请求头里写 `X-User-Id: 9999` 冒充别人。网关必须**覆盖**这个头，而不是「没有才加」。
4. **后端信任网关**：订单服务直接读 `X-User-Id`，自己不再校验 token。这样做成立的**前提是后端服务不能被外网直接访问**，只能经过网关。范例的 `docker-compose.yml` 里，三个后端服务都没有映射端口到宿主机，就是这个原因。

> 真实项目里 token 一般是 **JWT**：登录服务签发一段带签名的字符串，里面写着用户 id 和过期时间。网关用公钥验签、检查过期，就能取出用户 id，不需要查数据库，速度很快。范例里为了直观，用一张写死的「token → 用户」表代替。

### 第 4 步：按用户限流

内置的 `RequestRateLimiter` 用的是**令牌桶算法**：

```
桶里最多放 4 个令牌（burstCapacity），每秒往里补 2 个（replenishRate）。
每个请求拿走 1 个令牌，拿到了就放行，拿不到就返回 429。
```

比喻：前台给每位客人发一个小筐，筐里最多 4 张号码牌，每秒补 2 张。你可以一下子连用 4 张（允许突发），但用完了就只能等着每秒补的 2 张。和 4.1 节 Redis 的「固定窗口计数器」比，令牌桶没有窗口边界问题，又允许合理的突发，所以对外 API 一般用它。

限流器需要知道「按什么来限」，这就是 `KeyResolver`：

```java
@Bean
public KeyResolver userKeyResolver() {
    return exchange -> {
        String userId = exchange.getRequest().getHeaders().getFirst("X-User-Id");
        if (userId != null) {
            return Mono.just("user:" + userId);          // 登录了：每个用户一个桶
        }
        InetSocketAddress addr = exchange.getRequest().getRemoteAddress();
        return Mono.just("ip:" + addr.getAddress().getHostAddress());   // 没登录：按 IP
    };
}
```

为什么令牌桶要放在 **Redis** 里，而不是网关自己的内存？因为网关有多个实例。如果每个实例各算各的，用户被 Nginx 轮流分到两个网关，限额就变成了两倍。放在 Redis 里，所有网关实例看到的是同一个桶。范例里 Python 网关用了和 Spring 一模一样的 Redis key 格式（`request_rate_limiter.{order-route.user:1002}.tokens`），所以两种语言的网关共用一个桶，你跑 demo 时能看到：8 个请求被分到两个网关，仍然只有 4 个成功。

### 第 5 步：全局过滤器，给每个请求编号

```java
@Component
public class RequestIdGlobalFilter implements GlobalFilter, Ordered {
    @Override
    public Mono<Void> filter(ServerWebExchange exchange, GatewayFilterChain chain) {
        String incoming = exchange.getRequest().getHeaders().getFirst("X-Request-Id");
        String requestId = incoming != null ? incoming : UUID.randomUUID().toString().substring(0, 8);
        ServerHttpRequest req = exchange.getRequest().mutate()
                .headers(h -> h.set("X-Request-Id", requestId)).build();
        exchange.getResponse().getHeaders().set("X-Request-Id", requestId);
        return chain.filter(exchange.mutate().request(req).build())
                .doFinally(s -> log.info("{} {} {} -> {}", requestId, req.getMethod(),
                        req.getURI().getPath(), exchange.getResponse().getStatusCode()));
    }

    @Override
    public int getOrder() { return Ordered.HIGHEST_PRECEDENCE + 100; }   // 越小越先执行
}
```

**全局过滤器**（`GlobalFilter`）对所有路由生效，不用在配置里一条条写。请求编号会传给后端、写进响应头。用户报障时把编号给你，你就能在网关和后端的日志里找到同一个请求。这是「链路追踪」最朴素的形式，4.10 节会讲 OpenTelemetry 怎么把它做完整。

### 第 6 步：Python 版，把网关「拆开」看

Spring Cloud Gateway 帮你做了太多事，你可能会觉得网关很神秘。Python 版用一个文件、一百多行代码手写了同样的功能，让你看清**网关本质上就是一个插了一串过滤器的反向代理**。

[python/app/main.py](../../code/04-tools/gateway/python/app/main.py) 的主流程（节选）：

```python
async def handle(path, request, headers, request_id, client_ip):
    route = match(path)                                     # ② 断言：匹配路由
    if route is None:
        return error(404, "not_found", ...)

    headers.pop("x-user-id", None)                          # 不相信客户端自己带的 X-User-Id
    if route.auth:                                          # ③ 鉴权过滤器
        token = ...从 Authorization 里取...
        user_id = TOKEN_TO_USER.get(token)
        if user_id is None:
            return error(401, "unauthorized", ...)          # 短路
        headers.pop("authorization", None)
        headers["x-user-id"] = user_id

    if route.rate_limit:                                    # ④ 限流过滤器
        key = f"user:{user_id}" if user_id else f"ip:{client_ip}"
        allowed, remaining = await rate_limit(route.id, key, *route.rate_limit)
        if not allowed:
            return error(429, "too_many_requests", ...)

    downstream_path = path[len("/api"):]                    # ⑤ 去掉前缀
    attempts = 2 if request.method == "GET" else 1          # ⑥ 只有 GET 才重试
    for _ in range(attempts):
        target = route.next_instance()                      #    轮询选实例
        try:
            up = await client.request(request.method, target + downstream_path, headers=headers, ...)
            return Response(up.content, status_code=up.status_code, ...)
        except httpx.TransportError:                        #    连不上：换下一个实例
            continue
    return error(503, "service_unavailable", ...)
```

对照 Java 版的配置，一行一行都能对上。注意第 ⑥ 步：**只有 GET 请求才重试**。下单是 POST，如果第一次其实已经下单成功、只是响应在路上丢了，重试就会重复下单。重试只对**幂等**的请求安全（幂等：同一个请求执行一次和执行多次，结果一样）。第 5 章「幂等」一节会细讲。

### 第 7 步：跑起来看效果

```bash
cd code/04-tools/gateway
docker compose up --build
python scripts/demo.py         # 另开一个终端
```

实际输出（节选）：

```
======== 1) 负载均衡：连续查 6 次商品，看是哪个网关、哪个商品实例处理的 ========
第 1 次：HTTP 200  网关=python-gateway         商品实例=product-1
第 2 次：HTTP 200  网关=spring-cloud-gateway   商品实例=product-2
第 3 次：HTTP 200  网关=python-gateway         商品实例=product-2
第 4 次：HTTP 200  网关=spring-cloud-gateway   商品实例=product-1
...
======== 3) 带 token 下单，并且故意伪造 X-User-Id: 9999 ========
HTTP 200：订单属于用户 1001（伪造的 9999 被网关覆盖了）
订单服务实际收到的请求头：{'x-user-id': '1001', 'x-request-id': '6a3a38ce', 'x-forwarded-for': '172.17.0.1,172.17.0.5', 'x-real-ip': '172.17.0.1'}

======== 4) 限流：同一个用户 1 秒内连查 8 次订单（每秒补 2 个令牌，桶容量 4） ========
状态码： 200 200 200 200 429 429 429 429
```

再做两个破坏实验（README 里有完整命令）：

- `docker compose stop product-2`：网关的 GET 重试换到 product-1，用户完全无感。
- `docker compose stop java-gateway`：Nginx 连不上 Java 网关，`proxy_next_upstream` 自动换到 Python 网关，所有请求仍然返回 200。

这就是多层入口的意义：**每一层都能为下一层兜底**。

---

## 4.7.8 限流到底放在哪一层

限流可以在好几层做，它们不是互相替代，而是**层层设防**：

| 层 | 限什么 | 工具 | 目的 |
| --- | --- | --- | --- |
| 云 SLB / WAF / 高防 | 每秒几万次的攻击流量 | 云厂商的 DDoS 防护、WAF（网页应用防火墙） | 挡住攻击，保护整个机房 |
| Nginx | 按 IP、按连接数 | `limit_req`、`limit_conn` | 挡住明显的脚本刷接口，成本最低 |
| API 网关 | 按用户、按接口、按 App Key | Spring Cloud Gateway `RequestRateLimiter`、Kong rate-limiting 插件、Sentinel | 业务规则：免费用户每天 1000 次、每人每秒下单 2 次 |
| 服务内部 | 按资源（数据库连接、线程池） | Sentinel、Resilience4j | 保护自己不被压垮，第 5 章细讲 |

为什么 Nginx 不能代替网关做「按用户限流」？因为 Nginx 不知道用户是谁。很多用户在同一个公司、同一个小区，出口 IP 是一样的，按 IP 限流会误伤；而一个刷单的人可以换很多 IP。

为什么网关不能代替 Nginx 做「按 IP 粗限流」？可以做，但越早挡住越省资源。网关是 Java 程序，处理一个请求的成本比 Nginx 高得多，没必要让明显的垃圾请求走到这一层。

---

## 4.7.9 网关选型：Spring Cloud Gateway、Kong、APISIX、Envoy……

| 网关 | 底层 | 扩展方式 | 优点 | 代价 | 适合 |
| --- | --- | --- | --- | --- | --- |
| **Spring Cloud Gateway** | Java，Spring WebFlux + Netty | Java 写过滤器 | 和 Spring Cloud 全家桶（Nacos、Sentinel、LoadBalancer）无缝集成；Java 团队上手零成本 | 性能不如 C/Lua 实现；JVM 内存占用大 | **Java 微服务团队的默认选择** |
| **Kong** | Nginx + OpenResty（Lua） | 插件（Lua、Go 等），有大量现成插件 | 插件生态丰富：鉴权、限流、日志、监控开箱即用；有管理后台和 Admin API | 早期版本依赖 PostgreSQL；高级功能在企业版 | 多语言团队、对外开放 API |
| **Apache APISIX** | Nginx + OpenResty（Lua），配置存 etcd | 插件（Lua、Java、Go、Python、Wasm） | 性能高、配置**动态生效**不用 reload；国内社区活跃，中文资料多 | 需要维护 etcd | 多语言团队、对性能和动态配置要求高 |
| **Envoy**（及 Istio Gateway、Envoy Gateway） | C++ | 过滤器、Wasm、Lua | 云原生标配，服务网格（Istio）的数据面；支持 gRPC、HTTP/2 很好 | 配置复杂，学习曲线陡 | Kubernetes + 服务网格 |
| **Traefik** | Go | 中间件 | 和 Docker / Kubernetes 自动集成，自动发现服务、自动申请 HTTPS 证书 | 复杂业务规则写起来不如上面几个 | 中小规模、容器化部署 |
| **Nginx / OpenResty** | C + Lua | Lua 脚本 | 极致性能，什么都能写 | 要自己写 Lua，相当于自己造网关 | 有 Lua 能力的团队、极致性能 |
| **云 API 网关**（阿里云、腾讯云、AWS API Gateway） | 托管 | 控制台配置 | 免运维，自带 App Key、计费、文档门户 | 按调用量收费，量大时贵；和云厂商绑定 | 对外开放 API、Serverless 后端 |
| ~~Zuul 1~~ | Java，Servlet 阻塞模型 | Java | 历史上 Spring Cloud 第一代网关 | 已停止维护，性能差 | **新项目别用**，老项目逐步迁到 Spring Cloud Gateway |

### 怎么选

- **Java 团队、Spring Cloud 技术栈**：Spring Cloud Gateway。和注册中心、配置中心、Sentinel 天然集成，过滤器用 Java 写，团队都会。
- **多语言团队，或者希望网关「开箱即用」不写代码**：APISIX 或 Kong。国内团队选 APISIX 的更多，海外 Kong 更常见。
- **已经在 Kubernetes 上，准备上服务网格**：Envoy 系（Istio Ingress Gateway、Envoy Gateway），或者用 Kubernetes 新的 Gateway API 标准。
- **对外开放 API，不想运维**：云厂商的 API 网关。
- **还只是单体或两三个服务**：Nginx 就够了，先别上网关。

### Spring Cloud Gateway 的两个版本

Spring Cloud Gateway 现在有两种写法，别搞混：

| | WebFlux 版（`gateway-server-webflux`） | MVC 版（`gateway-server-webmvc`） |
| --- | --- | --- |
| 编程模型 | 响应式（Reactor、Netty） | 传统 Servlet，从 Spring Cloud 2023 开始提供，可配合 Java 21 虚拟线程 |
| 性能 | 高并发下资源占用少 | 配合虚拟线程也不错 |
| 上手 | 响应式代码（`Mono`、`Flux`）有学习成本 | 和普通 Spring MVC 一样 |
| 资料 | 多，主流 | 较新，资料少 |

本节范例用的是主流的 WebFlux 版。注意：WebFlux 版**不能**和 `spring-boot-starter-web` 放在同一个项目里。

---

## 4.7.10 高可用：入口层自己挂了怎么办

入口层在所有请求的必经之路上，它挂了等于全站挂。所以每一层都必须**多实例 + 前面有人做负载均衡**：

| 层 | 怎么做高可用 |
| --- | --- |
| 云 SLB | 云厂商负责，通常跨可用区部署 |
| Nginx | 至少 2 台，前面挂云 SLB；自建机房用 Keepalived 做虚拟 IP 漂移（主挂了备接管） |
| API 网关 | 至少 2 个实例，网关本身**无状态**（限流计数放 Redis，路由配置放配置中心），随时加减 |
| Redis（限流用） | 主从 + 哨兵；Redis 挂了时限流器默认放行，不能因为限流组件故障拒绝所有请求 |

还要注意**超时要一层比一层短**：

```
用户 App 超时 10 秒 > SLB 超时 8 秒 > Nginx 读超时 5 秒 > 网关响应超时 3 秒 > 服务调数据库超时 2 秒
```

如果反过来（比如网关超时 30 秒、Nginx 超时 5 秒），Nginx 早就给用户返回了 504，网关还在傻等后端，白白占着连接。

---

## 4.7.11 常见误区

| 误区 | 后果 | 正确做法 |
| --- | --- | --- |
| **把业务逻辑写进网关** | 网关越来越重，变成新的大单体；改一个业务规则要发布网关，而网关一发布就影响全站 | 网关只做横切的事（鉴权、限流、路由）；聚合多个接口用 BFF 服务 |
| **后端服务也暴露在外网** | 攻击者绕过网关直接调后端，伪造 `X-User-Id` 冒充任意用户 | 后端只在内网；或者后端校验请求确实来自网关（内网 IP 白名单、mTLS 双向证书） |
| **网关只部署一个实例** | 网关一挂，全站挂 | 至少 2 个实例，前面挂负载均衡器 |
| **对 POST 请求开重试** | 网络抖一下，用户被扣两次钱、下了两单 | 只对 GET 等幂等请求重试；非幂等请求要做幂等设计（第 5 章） |
| **没传 X-Forwarded-For** | 后端拿到的客户端 IP 全是 Nginx 的，按 IP 限流、风控全部失效 | Nginx 配 `proxy_set_header X-Forwarded-For`；网关配置信任的代理（Spring 的 `trusted-proxies`） |
| **直接相信客户端传来的 X-Forwarded-For** | 攻击者自己写一个假 IP，绕过 IP 限流 | 只信任**自己的**代理加上的那一段，取最右边由可信代理添加的地址 |
| **各层超时乱设** | 用户早就超时了，后端还在干活；或者 Nginx 504 了网关还在重试 | 超时从外到内逐层变短 |
| **忘了上传大小限制** | 用户上传 5MB 图片，Nginx 直接返回 413 | Nginx 的 `client_max_body_size` 默认只有 1MB，按业务调大 |
| **只有两三个服务就上全套网关** | 多一个组件、多一跳网络、多一个故障点，收益却很小 | 先用 Nginx 按路径转发 + 共享鉴权库，服务多了再上网关 |
| **用 Zuul 1 做新项目** | 停更、阻塞模型性能差 | Spring Cloud Gateway、APISIX、Kong |

---

## 4.7.12 检查清单

**设计入口层之前问自己**：

- [ ] 我的后端有几个服务？单体或两三个服务，是不是 Nginx 就够了？
- [ ] 静态资源能不能交给 CDN + 对象存储？
- [ ] HTTPS 证书放在哪一层？（通常是云 SLB 或 Nginx）
- [ ] 鉴权、限流的规则有多复杂？需不需要「知道用户是谁」？
- [ ] 团队用什么语言？选和技术栈匹配的网关。

**上线之前检查**：

- [ ] 每一层都至少 2 个实例，前面有负载均衡
- [ ] 后端服务不能被外网直接访问
- [ ] 网关覆盖（而不是追加）`X-User-Id` 这类身份头，去掉原始 token
- [ ] 正确传递 `X-Real-IP`、`X-Forwarded-For`，并只信任自己的代理
- [ ] 限流：Nginx 按 IP 粗限，网关按用户细限，计数放在 Redis
- [ ] 只对幂等请求（GET）开启重试
- [ ] 超时从外到内逐层变短
- [ ] 每个请求有编号，访问日志里能查到
- [ ] 网关里没有业务逻辑

---

## 动手练习

1. **跑起来**：在 [code/04-tools/gateway](../../code/04-tools/gateway/) 执行 `docker compose up --build` 和 `python scripts/demo.py`，对照输出读一遍 `nginx.conf`、`application.yml` 和 `python/app/main.py`。
2. **加权负载均衡**：把 `nginx.conf` 里 `java-gateway` 那一行改成 `weight=3`，执行 `docker compose restart nginx`，连续请求 8 次，数一数两个网关各处理了几次。
3. **加一条路由**：给商品服务加一个「后台管理」路由 `/admin/products/**`，要求必须是用户 1001 才能访问（其他用户返回 403）。Java 版和 Python 版各实现一次。提示：Java 可以再写一个 `AdminGatewayFilterFactory`，排在 `Auth` 后面。
4. **灰度发布**：再起一个 `product-3`，假装它是新版本。让 Java 网关只把 10% 的商品请求发给它。提示：Spring Cloud Gateway 有一个 `Weight` 断言（`Weight=group1, 9` 和 `Weight=group1, 1`），写两条路由。
5. **思考题**：一家公司有 2 个 Java 服务、1 个 Python 服务，日活 5 万，部署在阿里云 ECS 上，没有用 Kubernetes。他们问你：要不要上 Spring Cloud Gateway？要不要 Nginx？请给出你的入口层方案，并写清楚理由和「什么时候需要重新评估」。

<details>
<summary>练习 2 参考答案</summary>

`weight=3` 表示 Java 网关的权重是 Python 网关的 3 倍，8 个请求里大约 6 个给 Java 网关、2 个给 Python 网关。Nginx 用的是「平滑加权轮询」，不会连续 6 个都给 Java 再给 Python 2 个，而是穿插着分，比如 J J P J J J P J。

</details>

<details>
<summary>练习 3 参考思路</summary>

Java：

```java
@Component
public class AdminGatewayFilterFactory extends AbstractGatewayFilterFactory<Object> {
    public AdminGatewayFilterFactory() { super(Object.class); }
    @Override
    public GatewayFilter apply(Object config) {
        return (exchange, chain) -> {
            String uid = exchange.getRequest().getHeaders().getFirst("X-User-Id");
            if (!"1001".equals(uid)) {
                exchange.getResponse().setStatusCode(HttpStatus.FORBIDDEN);
                return exchange.getResponse().setComplete();
            }
            return chain.filter(exchange);
        };
    }
}
```

路由的 `filters` 写成 `- Auth`、`- Admin`、`- RewritePath=/admin/(?<rest>.*), /${rest}`。顺序很重要：`Admin` 依赖 `Auth` 先放好 `X-User-Id`。

Python：在 `Route` 里加一个 `admin_only: bool` 字段，在鉴权之后判断 `user_id != "1001"` 就返回 403。

注意 401 和 403 的区别：401 是「你是谁我不知道」（没登录），403 是「我知道你是谁，但你没权限」。

</details>

<details>
<summary>练习 4 参考思路</summary>

```yaml
- id: product-v1
  uri: lb://product-service
  predicates:
    - Path=/api/products/**
    - Weight=product-group, 9
  filters: [StripPrefix=1]
- id: product-v2
  uri: http://product-3:9000
  predicates:
    - Path=/api/products/**
    - Weight=product-group, 1
  filters: [StripPrefix=1]
```

同一个 `group` 里的路由按权重分流。更常见的做法是按用户灰度（比如只给内部员工、或者用户 id 尾号为 0 的用户），这样同一个用户的体验是稳定的，不会一会儿新版一会儿旧版。这需要自定义断言或过滤器，按 `X-User-Id` 来判断。

</details>

<details>
<summary>练习 5 参考思路</summary>

- 量级：日活 5 万，峰值 QPS 估算大约几十到一两百，一台 Nginx 绰绰有余。
- 服务只有 3 个，而且有两种语言。鉴权如果在每个服务里写，Java 和 Python 要各写一份。
- 推荐方案：**阿里云 SLB → 2 台 Nginx → 3 个服务**。Nginx 按路径转发（`/api/orders/` 到订单服务……）。鉴权有两个选择：
  - 简单：Java 写一个共享的鉴权 starter，Python 写一个中间件，各自校验 JWT。代码量很小。
  - 或者用 Nginx 的 `auth_request` 模块：每个请求先发一个子请求给「鉴权服务」校验 token，通过了再转发。
- 暂时**不上** Spring Cloud Gateway：服务少，多一个 Java 网关要多运维、多一跳网络，收益不大。
- 重新评估的信号：服务数超过 5 个；出现按用户、按接口的复杂限流需求；需要灰度发布；需要对外开放 API。到那时，考虑 Spring Cloud Gateway（团队以 Java 为主）或 APISIX（语言更多元）。

</details>

---

**上一节**：[4.6 MongoDB](./06-mongodb.md) ｜ **下一节**：[4.8 注册中心与配置中心：Nacos、Consul](./08-nacos-consul.md)
