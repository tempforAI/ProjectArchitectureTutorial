"""
第 4 章第 7 节视频：Nginx 与 API 网关（约 4 分钟）

预览：python ch04_07_nginx_gateway.py --preview /tmp/p.png
生成：python ch04_07_nginx_gateway.py ../ch04-07-nginx-gateway.mp4
"""
from explainer import (AMBER, BLUE, GREEN, MUTED, ORANGE, PINK, PURPLE, RED, TEAL, Arrow, Bars, Bubble, Card,
                       Code, Counter, Emoji, Flow, Mark, Node, Panel, Pulse, Text, Video)

v = Video("第 4 章 · 常用工具", "4.7 Nginx 与 API 网关", accent=TEAL, accent2=BLUE)

# ---------------------------------------------------------------- 片头
v.cover("Nginx 与 API 网关", "门迎、前台和负载均衡：系统的入口层",
        "这一节讲系统的入口层：Nginx和API网关。它们站在所有请求的最前面，决定一个请求能不能进来、该去哪里。",
        ["🚪", "🙋", "🧑‍💼", "⚖️"])

# ---------------------------------------------------------------- 1. 餐厅比喻
s = v.scene("先打个比方", "大餐厅门口的三道关")
s.say("你的小面馆变成了分区经营的大餐厅，每天几千个客人涌进来。门口要是没人管，一定乱套。")
guest = s.add(Node(120, 260, "客人", "🧑", BLUE, w=150, h=130), at="大餐厅")
mall = s.add(Node(365, 260, "商场大门", "🏬", PURPLE, w=170, h=130, sub="云负载均衡"), at="几千个")
door = s.add(Node(615, 260, "门迎", "🙋", TEAL, w=170, h=130, sub="Nginx"), at="门口")
desk = s.add(Node(865, 260, "前台领位", "🧑‍💼", AMBER, w=170, h=130, sub="API 网关"), at="没人管")
chef = s.add(Node(1130, 260, "各个档口", "👨‍🍳", GREEN, w=170, h=130, sub="后端服务"), at="乱套")
a1 = s.add(Arrow(guest, mall), at="乱套")
a2 = s.add(Arrow(mall, door), at="乱套")
a3 = s.add(Arrow(door, desk), at="乱套")
a4 = s.add(Arrow(desk, chef), at="乱套")
s.say("商场的保安把人流分到几个入口；门迎直接递菜单，再把客人带到人少的入口；前台核对预约，把你领到对应的区域，人太多就请你稍等。")
s.add(Flow([(120, 365), (1130, 365)], color=AMBER, count=4, speed=0.25, icon="🧑"), at="保安")
s.add(Bubble(365, 460, "分流到多个入口", w=210, color=PURPLE, tail="up"), at="保安")
s.add(Bubble(615, 460, "递菜单、分入口", w=210, color=TEAL, tail="up"), at="门迎")
s.add(Bubble(865, 460, "查预约、领位、限流", w=230, color=AMBER, tail="up"), at="前台")
s.add(Bubble(1130, 460, "只管做菜", w=170, color=GREEN, tail="up"), at="稍等")
s.say("对应到软件里：保安是云负载均衡器，门迎是Nginx，前台是API网关，档口就是你的各个服务。")
s.add(Pulse(door, TEAL, duration=2.5), at="门迎是")
s.add(Pulse(desk, AMBER, duration=2.5), at="前台是")

# ---------------------------------------------------------------- 2. 痛点
s = v.scene("没有网关时", "每个服务都在重复劳动")
s.say("先看没有网关会怎样。系统拆成了商品、订单、支付、用户四个服务，App要记住四个地址。")
app = s.add(Node(150, 360, "App", "📱", BLUE, w=150, h=130), at="App")
names = [("商品服务", "📦"), ("订单服务", "🧾"), ("支付服务", "💳"), ("用户服务", "👤")]
svcs, arrows = [], []
for i, (n, ic) in enumerate(names):
    c = s.add(Card(700, 170 + i * 120, 330, 96, n, "鉴权 · 限流 · 日志 · 跨域", ic, BLUE, size=24),
              at="四个服务")
    svcs.append(c)
    arrows.append(s.add(Arrow(app, c, curve=0.0), at="四个地址"))
s.say("更糟的是，每个服务都要自己写一遍鉴权、限流、日志。规则一升级，总有一个忘了改，安全漏洞就出来了。")
marks = [s.add(Mark(915, 170 + i * 120, ok=False, size=46), at="自己写一遍") for i in range(4)]
dup = s.add(Bubble(1120, 280, "同一套代码写了四遍", w=220, color=RED, tail="left"), at="忘了改")
s.say("有了网关，App只认一个入口。鉴权、限流这些和业务无关的事，在网关统一做一次，服务只管业务。")
for el in svcs + arrows + marks + [dup]:
    s.hide(el, at="有了网关")
gw = s.add(Node(470, 360, "API 网关", "🧑‍💼", AMBER, w=190, h=140, sub="鉴权 限流 路由"), at="只认一个入口")
ga = s.add(Arrow(app, gw), at="只认一个入口")
s.add(Flow(ga, color=AMBER, count=2, speed=0.6), at="统一做一次")
for i, (n, ic) in enumerate(names):
    c = s.add(Card(930, 170 + i * 120, 260, 90, n, "只写业务", ic, GREEN, size=24), at="服务只管业务")
    s.add(Arrow(gw, c), at="服务只管业务")

# ---------------------------------------------------------------- 3. 反向代理 + 负载均衡
s = v.scene("反向代理与负载均衡", "Nginx 的老本行")
s.say("Nginx是一个反向代理。用户以为自己在访问网站，其实是在和Nginx说话，Nginx再把请求转给后面真正干活的程序。")
user = s.add(Node(140, 340, "用户", "🧑", BLUE, w=150, h=130), at="用户")
ngx = s.add(Node(470, 340, "Nginx", "🙋", TEAL, w=180, h=140, sub="反向代理"), at="Nginx说话")
ua = s.add(Arrow(user, ngx), at="Nginx说话")
s.add(Flow(ua, color=AMBER, count=3, speed=0.5), at="转给后面")
insts = []
for i in range(3):
    insts.append(s.add(Card(950, 190 + i * 150, 230, 100, f"实例 {i + 1}", "同一个程序", "🖥️", GREEN, size=24),
                       at="真正干活"))
s.say("同一个程序跑了好几份，Nginx按轮询把请求轮流分给它们，这叫负载均衡。配置不一样还可以加权，按最少连接分。")
ia = [s.add(Arrow(ngx, c), at="轮流分给") for c in insts]
for k, a in enumerate(ia):
    s.add(Flow(a, color=GREEN, count=1, speed=0.45), at="轮流分给" if k == 0 else ("这叫" if k == 1 else "负载均衡"))
s.say("如果实例三连续失败几次，Nginx就暂时不给它分了，请求自动转给另外两个，用户完全无感。")
s.add(Mark(1110, 490, ok=False, size=50), at="实例三")
s.add(Bubble(470, 530, "max_fails 被动健康检查", w=300, color=TEAL, tail="up"), at="暂时不给")

# ---------------------------------------------------------------- 4. 完整旅程
s = v.scene("一个请求的完整旅程", "SLB → Nginx → 网关 → 服务")
s.say("在中大型系统里，一个下单请求要经过好几层。最外面是云厂商的负载均衡器，它管公网入口、HTTPS证书和跨机器分流。")
u = s.add(Node(95, 340, "用户", "📱", BLUE, w=130, h=120), at="下单请求")
slb = s.add(Node(320, 340, "云 SLB", "🏬", PURPLE, w=170, h=130, sub="证书 · 分流"), at="负载均衡器")
s.add(Arrow(u, slb), at="负载均衡器")
s.add(Bubble(320, 180, "不懂业务，只管分流", w=240, color=PURPLE, tail="down"), at="跨机器分流")
s.say("第二层是Nginx，处理静态文件、按IP粗略限流，把接口请求转给网关。")
n1 = s.add(Card(560, 260, 170, 80, "Nginx 1", "", "🙋", TEAL, size=22), at="第二层")
n2 = s.add(Card(560, 420, 170, 80, "Nginx 2", "", "🙋", TEAL, size=22), at="第二层")
s.add(Arrow(slb, n1), at="第二层")
s.add(Arrow(slb, n2), at="第二层")
s.say("第三层是API网关，它认识用户，负责鉴权、按用户限流、按服务名路由。最后，请求才到达订单服务。")
g1 = s.add(Card(820, 260, 180, 80, "网关 1", "", "🧑‍💼", AMBER, size=22), at="第三层")
g2 = s.add(Card(820, 420, 180, 80, "网关 2", "", "🧑‍💼", AMBER, size=22), at="第三层")
for a_ in (n1, n2):
    for b_ in (g1, g2):
        s.add(Arrow(a_, b_, color=MUTED, width=2), at="第三层")
order = s.add(Node(1120, 340, "订单服务", "🧾", GREEN, w=180, h=130, sub="× 3 实例"), at="订单服务")
s.add(Arrow(g1, order), at="订单服务")
s.add(Arrow(g2, order), at="订单服务")
s.add(Flow([(160, 340), (235, 340), (475, 260), (730, 260), (910, 260), (1030, 340)], color=AMBER, count=2,
           speed=0.3, icon="📨"), at="最后")
s.say("记住一个原则：越往外越快、越不懂业务；越往里越懂业务。每一层只做自己最擅长的事。")
s.add(Text(640, 560, "越往外：越快、越通用        越往里：越懂业务", 24, AMBER, bold=True), at="记住")

# ---------------------------------------------------------------- 5. 过滤器链
s = v.scene("网关里面发生了什么", "路由 + 断言 + 过滤器")
s.say("网关的核心是一条过滤器链。请求先拿到一个编号，再按路径找到路由，然后依次经过鉴权、限流，最后选一个实例转发。")
steps = [("请求编号", "🏷️", BLUE), ("匹配路由", "🧭", PURPLE), ("鉴权", "🔐", AMBER), ("限流", "🚦", ORANGE),
         ("负载均衡", "⚖️", TEAL), ("订单服务", "🧾", GREEN)]
cards = []
step_ats = ["编号", "找到路由", "鉴权", "限流", "选一个实例", "转发"]
for i, (n, ic, col) in enumerate(steps):
    cards.append(s.add(Card(125 + i * 206, 270, 186, 120, n, "", ic, col, layout="col", size=22), at=step_ats[i]))
for i in range(5):
    s.add(Arrow(cards[i], cards[i + 1], width=2.5), at="依次经过" if i < 3 else "选一个实例")
s.add(Flow([(125, 365), (1155, 365)], color=GREEN, count=2, speed=0.3, icon="📨"), at="最后")
s.say("任何一个过滤器都可以短路。没带token，鉴权直接返回401；同一个用户点得太快，限流返回429。请求根本到不了后端。")
s.add(Bubble(537, 450, "401 未登录，就停在这里", w=270, color=RED, tail="up"), at="401")
s.add(Bubble(743, 540, "429 太频繁，稍后再试", w=260, color=ORANGE, tail="up"), at="429")
s.add(Pulse(cards[2], RED, duration=2.0), at="鉴权直接")
s.add(Pulse(cards[3], ORANGE, duration=2.0), at="限流返回")

# ---------------------------------------------------------------- 6. Java 代码
s = v.scene("Spring Cloud Gateway", "配置为主，代码为辅")
s.say("先看Java版。Spring Cloud Gateway的路由几乎全写在配置文件里。订单路由匹配斜杠api斜杠orders，转给订单服务。")
yml = """routes:
  - id: order-route
    uri: lb://order-service      # 按服务名负载均衡
    predicates:
      - Path=/api/orders/**      # 断言：路径匹配
    filters:
      - Auth                     # 自己写的鉴权过滤器
      - StripPrefix=1            # 去掉 /api 前缀
      - name: RequestRateLimiter # 内置限流：令牌桶
        args:
          redis-rate-limiter.replenishRate: 2
          redis-rate-limiter.burstCapacity: 4
          key-resolver: "#{@userKeyResolver}"
"""
c1 = s.add(Code(60, 125, 700, 470, yml, "yaml", "application.yml", size=17, type_speed=90), at="先看")
s.focus(c1, [3, 4, 5], at="订单路由")
s.say("过滤器按顺序执行：先鉴权，再去掉前缀，再限流。限流用令牌桶，每秒补两个令牌，桶里最多四个，计数放在Redis里，多个网关实例共享。")
s.focus(c1, [6, 7, 8], at="先鉴权")
s.focus(c1, [9, 10, 11, 12, 13], at="限流用令牌桶")
s.add(Card(1010, 200, 380, 110, "令牌桶", "每秒补 2 个，最多存 4 个", "🪣", ORANGE, size=26), at="令牌桶")
s.add(Card(1010, 350, 380, 110, "放在 Redis", "多个网关共用一个桶", "🧠", RED, size=26), at="计数放在")
s.add(Card(1010, 500, 380, 100, "按用户限", "KeyResolver 决定按什么限", "👤", BLUE, size=24), at="共享")

s2 = v.scene("自定义鉴权过滤器", "三件事：校验、换身份、短路")
s2.say("配置写不出校验token这种逻辑，就写一个过滤器。拿到token，查出用户。查不到，直接返回401，请求就停在网关了。")
java = """public GatewayFilter apply(Object config) {
  return (exchange, chain) -> {
    String token = bearerToken(exchange);
    String userId = TOKEN_TO_USER.get(token);
    if (userId == null) {
      return reject(exchange, 401);   // 短路
    }
    ServerHttpRequest req = exchange.getRequest()
        .mutate().headers(h -> {
          h.remove("Authorization");    // 不外传 token
          h.set("X-User-Id", userId);   // 覆盖伪造值
        }).build();
    return chain.filter(exchange.mutate()
        .request(req).build());
  };
}"""
c2 = s2.add(Code(60, 125, 720, 490, java, "java", "AuthGatewayFilterFactory.java", size=17, type_speed=80),
            at="配置写不出")
s2.focus(c2, [3, 4], at="拿到token")
s2.focus(c2, [5, 6, 7], at="直接返回")
s2.say("查到了，就把token拿掉，换成X-User-Id传给后端。注意是覆盖，因为客户端可能自己伪造这个头，冒充别人。")
s2.focus(c2, [8, 9, 10, 11, 12], at="把token拿掉")
s2.add(Bubble(1030, 230, "客户端伪造 X-User-Id: 9999", w=330, color=RED, tail="down", icon="🕵️"), at="伪造")
s2.add(Card(1030, 400, 330, 110, "网关覆盖为 1001", "后端只信网关给的身份", "🛡️", GREEN, size=24), at="冒充别人")
s2.say("后端可以放心用这个身份，前提是后端服务不能被外网直接访问，只能经过网关。")
s2.add(Text(1030, 540, "后端只在内网！", 28, AMBER, bold=True), at="前提是")

# ---------------------------------------------------------------- 7. Python 版 + 效果
s = v.scene("Python 版：把网关拆开看", "就是一个插了过滤器的反向代理")
s.say("Python版用一百多行代码手写了同样的网关。你会发现，网关本质上就是一个反向代理，中间插了一串过滤器。")
py = """route = match(path)                    # 匹配路由
if route.auth:                          # 鉴权
    user_id = TOKEN_TO_USER.get(token)
    if user_id is None:
        return error(401, "unauthorized")
    headers["x-user-id"] = user_id
if route.rate_limit:                    # 限流
    ok, left = await rate_limit(route.id, key, 2, 4)
    if not ok:
        return error(429, "too_many_requests")
attempts = 2 if method == "GET" else 1  # 只重试 GET
for _ in range(attempts):
    target = route.next_instance()      # 轮询选实例
    ...转发，连不上就换下一个..."""
c3 = s.add(Code(40, 125, 720, 470, py, "python", "python/app/main.py", size=17, type_speed=90), at="Python版")
s.focus(c3, [1, 2, 3, 4, 5, 6, 7, 8, 9, 10], at="插了一串")
s.say("注意最后这几行：只有GET请求才会换实例重试。下单是POST，重试可能会重复下单。")
s.focus(c3, [11, 12, 13, 14], at="只有GET")
s.say("跑一下示例：同一个用户一秒内查八次订单，四次成功，四次被限流。哪怕八个请求被分到了Java和Python两个网关，结果也一样。")
s.add(Bars(800, 230, [("成功", 4, GREEN), ("被限流", 4, RED)], max_value=8, length=230, label_w=110, unit=" 次",
           gap=90), at="四次成功")
s.add(Card(1010, 470, 380, 100, "两个网关，一个桶", "Redis 里共享令牌桶", "🪣", ORANGE, size=24), at="哪怕")

# ---------------------------------------------------------------- 8. 三者对比
s = v.scene("三者怎么分工", "SLB、Nginx、API 网关")
s.say("把三者放在一起比一比。云负载均衡器最外层、最快、免运维，但完全不懂业务。")
s.table(70, 140, [230, 300, 300, 310], ["", "云 SLB / ALB", "Nginx", "API 网关"],
        [["位置", "最外层公网入口", "第二层", "服务前最后一层"],
         ["懂用户是谁", "❌", "❌", "✅"],
         ["性能", "极高", "极高", "高"],
         ["拿手好戏", "证书、跨机分流", "静态文件、按 IP 限流", "鉴权、按用户限流、路由"],
         ["运维成本", "低（托管）", "中", "中到高"]],
        row_h=72, size=21, highlight_col=3)
s.say("Nginx擅长静态文件和按IP粗限流；网关是唯一懂用户的，所以鉴权和按用户限流都放在网关。")

# ---------------------------------------------------------------- 9. 什么时候用
s = v.scene("什么时候该上网关", "先数一数你有几个服务")
s.say("什么时候该上网关？先数一数服务。单体应用，一个Nginx加应用就够了。两到四个服务，规则不复杂，Nginx按路径转发，加一个共享的鉴权库就行。"
      "五个以上，或者有多种语言、要按用户限流、要灰度发布，就该上网关了。")
s.tree({"q": (640, 170, "后端有几个服务？", "q"),
        "a": (200, 330, "单体：Nginx + 应用", "a"),
        "b": (640, 330, "2 到 4 个：规则复杂吗？", "q"),
        "c": (1080, 330, "5 个以上：上网关", "a"),
        "d": (470, 500, "不复杂：Nginx + 鉴权库", "a"),
        "e": (840, 500, "复杂 / 多语言：上网关", "a")},
       [("q", "a", "1 个"), ("q", "b", "少"), ("q", "c", "多"), ("b", "d", "否"), ("b", "e", "是")],
       ats=["先数一数", "单体应用", "两到四个", "五个以上", "规则不复杂", "多种语言"], w=300, h=66, size=20)
s.say("千万别把业务逻辑塞进网关，它会变成一个新的大单体，而且一出问题全站都挂。")
s.add(Bubble(1060, 560, "网关里不写业务！", w=230, color=RED, tail=None, icon="⚠️"), at="千万别")

# ---------------------------------------------------------------- 10. 工具点名
s = v.scene("网关怎么选", "按技术栈挑")
s.say("最后点名几个常用网关。Java团队用Spring Cloud Gateway，和注册中心、Sentinel天然集成。")
tools = [("Spring Cloud Gateway", "Java 团队默认", "🍃", GREEN, None),
         ("Kong", "插件多，OpenResty", "🦍", BLUE, "Kong"),
         ("APISIX", "高性能，动态配置", "⚡", AMBER, "APISIX"),
         ("Envoy / Istio", "Kubernetes 服务网格", "🕸️", PURPLE, "Envoy"),
         ("Traefik", "容器自动发现", "🐳", TEAL, "Traefik"),
         ("云 API 网关", "对外开放 API，免运维", "☁️", PINK, "云API网关"),
         ("Nginx / OpenResty", "极致性能，自己写 Lua", "🙋", TEAL, "Nginx加Lua"),
         ("Zuul 1", "已停更，新项目别用", "🪦", RED, "Zuul")]


def tool_card(i):
    n, sub, ic, col, _ = tools[i]
    return Card(175 + (i % 4) * 310, 230 + (i // 4) * 200, 290, 150, n, sub, ic, col, layout="col", size=22)


s.add(tool_card(0), at="Spring")
hint = s.add(Bubble(640, 330, "过滤器用 Java 写，和 Nacos、Sentinel 天然集成", w=470, color=GREEN, tail=None, icon="🍃"),
             at="注册中心")
s.say("多语言团队可以选Kong或APISIX，插件开箱即用。上了Kubernetes和服务网格，用Envoy。对外开放API又不想运维，用云API网关。"
      "Traefik适合容器环境，Nginx加Lua追求极致性能，老的Zuul已经停更了。")
s.hide(hint, at="多语言")
for i in range(1, len(tools)):
    s.add(tool_card(i), at=tools[i][4])

# ---------------------------------------------------------------- 11. 总结
s = v.scene("一句话总结", "")
s.say("总结一下。Nginx是门迎，又快又稳地把请求分出去；网关是前台，懂用户、懂规则；每一层都要多实例，后端只在内网。服务少的时候，先别急着上网关。代码在仓库里，一条命令就能跑起来。")
s.add(Emoji(200, 300, "🙋", 110, float_amp=5), at="Nginx是门迎")
s.add(Emoji(200, 470, "🧑‍💼", 110, float_amp=5), at="网关是前台")
s.bullets(320, 200, [("⚡", "Nginx：静态文件、反向代理、负载均衡、按 IP 限流"),
                     ("🔐", "API 网关：鉴权、按用户限流、路由、灰度"),
                     ("🧱", "每层多实例，后端只在内网，超时逐层变短"),
                     ("🐢", "服务少时：Nginx + 共享鉴权库就够"),
                     ("💻", "docker compose up --build 跑起来试试")],
          ats=["Nginx是门迎", "网关是前台", "每一层", "服务少", "代码在仓库"], size=24, max_w=860, gap=80)

if __name__ == "__main__":
    v.main("../ch04-07-nginx-gateway.mp4")
