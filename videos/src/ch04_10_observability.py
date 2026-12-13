"""
第 4 章第 10 节视频：可观测性，Prometheus、Grafana、ELK（约 4 分半）

预览：python ch04_10_observability.py --preview /tmp/p.png
生成：python ch04_10_observability.py ../ch04-10-observability.mp4
"""
from explainer import (AMBER, BLUE, GREEN, MUTED, ORANGE, PURPLE, RED, TEAL, Arrow, Bars, Bubble, Card, Code,
                       Counter, Emoji, Flow, Mark, Node, Pulse, Rect, Text, Video)

v = Video("第 4 章 · 常用工具", "4.10 可观测性", accent=ORANGE, accent2=TEAL)

v.cover("可观测性", "指标 · 日志 · 链路：Prometheus、Grafana、ELK",
        "这一节讲可观测性。系统出了问题，不用登录服务器，只看指标、日志和链路，就能知道哪里坏了、为什么坏了。",
        ["📊", "📜", "🧵", "🚨"])

# ---------------------------------------------------------------- 1. 比喻
s = v.scene("先打个比方", "后厨的大屏、流转单和录像")
s.say("晚上好几桌客人投诉上菜慢。店长先看后厨墙上的大屏：出餐时间从十五分钟涨到了四十分钟。大屏告诉你，出事了。")
screen = s.add(Node(220, 300, "后厨大屏", "📊", ORANGE, w=220, h=150, sub="指标"), at="大屏")
s.add(Counter(220, 450, 15, 40, fmt="出餐 {:.0f} 分钟", size=30, color=RED, duration=2.0), at="四十分钟")
s.say("再拿起一张慢订单的流转单：切配两分钟，炒制三分钟，传菜等了三十分钟。流转单告诉你，慢在哪一步。")
ticket = s.add(Node(640, 300, "订单流转单", "🧾", TEAL, w=220, h=150, sub="链路"), at="流转单")
s.add(Bubble(640, 470, "传菜等了 30 分钟", w=240, color=TEAL, tail="up"), at="传菜")
s.say("最后翻录像和值班日志：传菜员请假了一个。日志告诉你，具体发生了什么。三样东西靠订单上的单号串在一起，软件里它叫traceId。")
logs = s.add(Node(1060, 300, "录像和日志", "📼", PURPLE, w=220, h=150, sub="日志"), at="翻录像")
s.add(Arrow(screen, ticket, color=MUTED), at="具体发生了什么")
s.add(Arrow(ticket, logs, color=MUTED), at="具体发生了什么")
s.add(Bubble(640, 160, "单号 = traceId", w=240, color=AMBER, tail="down", icon="🔗"), at="单号")

# ---------------------------------------------------------------- 2. 痛点
s = v.scene("没有可观测性的时候", "用户比你先知道")
s.say("没有可观测性时，大促当晚下单出了问题。九点零三分，用户在网上吐槽。九点二十，开发登录服务器翻日志，几十台机器，看不出头绪。")
tl = [("21:03", "用户在网上吐槽", "😡", RED), ("21:20", "登录服务器翻日志", "🔍", AMBER),
      ("21:40", "猜是数据库，结果不是", "🤔", AMBER), ("22:30", "各团队都说我这正常", "🤷", MUTED)]
for i, (t, d, ic, col) in enumerate(tl[:2]):
    s.add(Card(185 + i * 305, 230, 280, 120, t, d, ic, col, size=24), at=["九点零三分", "九点二十"][i])
s.say("有人猜是数据库，结果不是。一个半小时后，各个团队还在说，我这边正常啊。问题是：没人第一时间知道，也没有一条贯穿全程的证据。")
for i, (t, d, ic, col) in enumerate(tl[2:], start=2):
    s.add(Card(185 + i * 305, 230, 280, 120, t, d, ic, col, size=24), at=["数据库", "我这边正常"][i - 2])
s.add(Bubble(640, 470, "没有告警 · 日志散落 · 链路断开", w=420, color=RED, tail=None, icon="⚠️"), at="贯穿全程")

# ---------------------------------------------------------------- 3. 三大支柱
s = v.scene("三大支柱", "各管一段，缺一不可")
s.say("可观测性有三大支柱。指标是一组随时间变化的数字，回答整体怎么样。日志是一条条事件记录，回答那一刻发生了什么。链路记录一次请求经过的每个环节，回答慢在哪一步。")
cols = [("指标", "整体怎么样？", "QPS · 错误率 · P99", "📊", ORANGE),
        ("日志", "那一刻发生了什么？", "payment declined", "📜", PURPLE),
        ("链路", "慢在哪一步？", "扣款 841ms", "🧵", TEAL)]
for i, (t, q, ex, ic, col) in enumerate(cols):
    s.add(Card(240 + i * 400, 230, 340, 130, t, q, ic, col, size=26), at=["指标是", "日志是", "链路记录"][i])
    s.add(Text(240 + i * 400, 330, ex, 20, MUTED), at=["回答整体", "那一刻发生了", "慢在哪一步"][i])
s.say("排查问题的顺序是从面到点：指标告警说出事了，看板缩小范围，链路找到慢的那一步，再用traceId搜日志看细节。")
steps = [("告警", ORANGE), ("看板", ORANGE), ("链路", TEAL), ("日志", PURPLE)]
prev = None
for i, (t, col) in enumerate(steps):
    c = s.add(Card(190 + i * 300, 500, 200, 80, t, "", "", col, size=26), at=["告警", "看板", "链路找到", "搜日志"][i])
    if prev:
        a = s.add(Arrow(prev, c, color=col), at=["告警", "看板", "链路找到", "搜日志"][i])
        s.add(Flow(a, color=col, count=1, speed=0.7), at=["告警", "看板", "链路找到", "搜日志"][i])
    prev = c

# ---------------------------------------------------------------- 4. Prometheus
s = v.scene("指标：Prometheus 怎么采集", "定时来拉")
s.say("Prometheus的方式是拉：每个服务暴露一个指标接口，Prometheus每十五秒来读一次，存进时序数据库。服务挂了，拉不到数据，这本身就是一个告警信号。")
j = s.add(Card(200, 220, 280, 100, "order-java", "/actuator/prometheus", "☕", BLUE, size=22), at="指标接口")
p = s.add(Card(200, 400, 280, 100, "order-python", "/metrics", "🐍", GREEN, size=22), at="指标接口")
prom = s.add(Node(640, 310, "Prometheus", "🔥", ORANGE, w=220, h=150, sub="时序数据库"), at="Prometheus的方式")
for c in (j, p):
    a = s.add(Arrow(prom, c, color=ORANGE, dashed=True, label="每 15 秒拉"), at="十五秒")
    s.add(Flow(a, color=ORANGE, count=1, speed=0.5), at="十五秒")
s.say("Grafana从Prometheus查数据画成看板。告警规则也写在Prometheus里，触发后由告警管理器去重、分组，再发到群里。")
g = s.add(Card(1060, 220, 280, 100, "Grafana", "看板", "📈", TEAL, size=24), at="Grafana")
al = s.add(Card(1060, 400, 280, 100, "告警管理器", "去重 · 分组 · 通知", "🚨", RED, size=22), at="告警规则")
s.add(Arrow(prom, g, color=TEAL), at="画成看板")
s.add(Arrow(prom, al, color=RED), at="触发后")
s.add(Bubble(640, 560, "计数用 Counter · 当前值用 Gauge · 耗时用 Histogram", w=600, color=BLUE, tail=None),
      at="发到群里")

# ---------------------------------------------------------------- 5. P99
s = v.scene("为什么看 P99，不看平均值", "长尾用户也是用户")
s.say("一百个请求，九十九个用了五十毫秒，一个用了五秒。平均值大约一百毫秒，看着很健康。")
s.add(Bars(180, 200, [("99 个请求", 50, GREEN), ("1 个请求", 5000, RED)], max_value=5000, length=470, bar_h=40,
           gap=70, size=22, label_w=150, unit=" ms"), at="一百个请求")
s.add(Card(1060, 230, 320, 110, "平均值", "约 100 ms，看着很健康", "😌", GREEN, size=26), at="平均值")
s.say("可P九十九是五秒，说明有百分之一的用户等了五秒。每天一百万次请求，就是一万个人在卡顿。所以看板上要同时看P五十、P九十五和P九十九。")
s.add(Card(1060, 380, 320, 110, "P99", "约 5 秒，1% 用户在卡顿", "😫", RED, size=26), at="五秒")
s.add(Counter(640, 470, 0, 10000, fmt="每天 {:,.0f} 人卡顿", size=36, color=RED, duration=2.0), at="一万个人")
s.add(Bubble(640, 570, "Java 要打开 percentiles-histogram 才能算分位数", w=560, color=AMBER, tail=None, icon="💡"),
      at="P五十")

# ---------------------------------------------------------------- 6. Java 代码
s = v.scene("Java：Micrometer 一次埋点两份收获", "Observation")
s.say("Java版加上Actuator和Micrometer，HTTP耗时、JVM内存这些指标自动就有了。业务步骤用Observation埋点，一次调用，同时得到一个耗时指标和一段链路。")
java = """// 计数器：Prometheus 里叫 orders_placed_total
Counter.builder("orders.placed").tag("result", "success")
        .register(meters);

// 一次埋点 = 指标 inventory_check_seconds + 链路 inventory.check
Observation.createNotStarted("inventory.check", observations)
        .lowCardinalityKeyValue("sku", sku)
        .observe(() -> checkStock(sku));

boolean paid = Observation.createNotStarted("payment.charge", observations)
        .observe(() -> charge(order));
if (!paid) {
    failed.increment();
    log.error("order failed: payment declined, user={}", userId);  // 自动带 traceId
}"""
c = s.add(Code(40, 125, 900, 470, java, "java", "OrderService.java", size=17, type_speed=120), at="Java版")
s.focus(c, [5, 6, 7, 8], at="Observation")
s.say("要注意，进指标的标签必须是有限的枚举值，比如商品类型。用户编号、订单号放进去，时间序列会爆炸。")
s.focus(c, [7], at="枚举值")
s.add(Bubble(1100, 300, "标签别放用户编号、订单号", w=330, color=RED, tail=None, icon="💥"), at="爆炸")
s.add(Bubble(1100, 450, "日志自动带上 traceId", w=300, color=PURPLE, tail=None, icon="🔗"), at="时间序列")

# ---------------------------------------------------------------- 7. Python 代码
s = v.scene("Python：指标名和 Java 对齐", "一个看板看两种语言")
s.say("Python版用prometheus client定义指标，名字和标签特意和Java版对齐，这样一个Grafana看板就能同时看两个服务。")
py = """HTTP_REQUESTS = Histogram("http_server_requests_seconds", "HTTP 耗时",
    ["application", "method", "uri", "status", "outcome"])
ORDERS = Counter("orders_placed", "下单次数", ["application", "result"])

@app.middleware("http")
async def record_http_metrics(request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    uri = request.scope["route"].path      # 用路由模板，不用真实路径
    HTTP_REQUESTS.labels(APP, request.method, uri, ...).observe(
        time.perf_counter() - start)
    return response

with tracer.start_as_current_span("payment.charge"):   # 链路
    paid = await charge(order)"""
c = s.add(Code(40, 125, 900, 480, py, "python", "python/app/main.py", size=17, type_speed=120), at="Python版")
s.focus(c, [1, 2, 3], at="名字和标签")
s.say("中间件记录每个请求的耗时，标签用路由模板而不是真实路径。业务步骤用OpenTelemetry开一段span，效果和Java一样。")
s.focus(c, [9], at="路由模板")
s.focus(c, [14, 15], at="OpenTelemetry")
s.add(Card(1100, 300, 300, 100, "同名指标", "一个看板两种语言", "🤝", GREEN, size=22), at="效果和Java一样")

# ---------------------------------------------------------------- 8. 事故演练
s = v.scene("制造一次事故", "示例代码实测")
s.say("用示例脚本注入故障：百分之三十的扣款失败，每次扣款再慢八百毫秒。一分钟后，两条告警都触发了：错误率约百分之二十八，P九十九接近一秒。")
s.add(Bars(150, 170, [("错误率 %", 27.2, RED), ("P99 ms", 974, ORANGE)], max_value=1000, length=380, bar_h=36,
           gap=60, size=20, label_w=130), at="错误率")
s.add(Card(330, 340, 400, 90, "OrderHighErrorRate", "firing", "🚨", RED, size=20), at="告警都触发")
s.add(Card(330, 450, 400, 90, "OrderSlowP99", "firing", "🐢", ORANGE, size=20), at="告警都触发")
s.say("拿失败请求返回的traceId去Jaeger里搜，瀑布图一目了然：整个请求八百七十毫秒，扣款占了八百四十。")
s.add(Text(720, 180, "Jaeger：trace 30119eeb…", 22, TEAL, align="left"), at="Jaeger")
rows = [("POST /api/orders", 872, BLUE), ("inventory.check", 21, GREEN), ("payment.charge", 841, RED)]
for i, (n, ms, col) in enumerate(rows):
    s.add(Text(720, 240 + i * 60, n, 19, MUTED, align="left"), at="瀑布图")
    x0 = 920 if i < 2 else 920 + 21 * 300 / 872
    s.add(Rect(x0, 228 + i * 60, max(6, ms * 300 / 872), 28, color=col, grow="right"), at="瀑布图")
s.add(Mark(1240, 362, ok=False, size=34), at="扣款占了")
s.say("再用同一个traceId搜日志，看到支付被拒绝的那一行。整个过程，没有登录任何一台服务器。")
s.add(Card(950, 470, 560, 90, "order failed: payment declined", "traceId 30119eeb… user=u39", "📜", PURPLE,
           size=20), at="搜日志")
s.add(Bubble(950, 590, "告警 → 看板 → 链路 → 日志", w=360, color=GREEN, tail=None, icon="✅"), at="没有登录")

# ---------------------------------------------------------------- 9. 日志和链路工具
s = v.scene("日志和链路用什么存", "ELK、Loki、OpenTelemetry")
s.say("日志先要结构化，输出成JSON，字段名统一。存储有两种思路：ELK对内容做全文索引，搜索最强，但费内存和磁盘；Loki只索引标签，便宜，适合按服务和traceId查。")
s.add(Card(330, 220, 480, 110, "ELK", "全文索引 · 搜索最强 · 成本高", "🔎", AMBER, size=24), at="ELK")
s.add(Card(330, 360, 480, 110, "Loki", "只索引标签 · 便宜 · 配 Grafana", "🪵", GREEN, size=24), at="Loki")
s.say("链路方面，OpenTelemetry是统一的埋点标准，代码只依赖它，后端可以换成Jaeger或者Tempo。SkyWalking是一整套方案，Java加个探针就能无侵入接入，国内很流行。")
otel = s.add(Node(960, 220, "OpenTelemetry", "📐", BLUE, w=280, h=150, sub="埋点标准"), at="OpenTelemetry")
jg = s.add(Card(860, 420, 200, 90, "Jaeger", "", "🗄️", TEAL, size=22), at="Jaeger")
tp = s.add(Card(1100, 420, 200, 90, "Tempo", "", "🗄️", TEAL, size=22), at="Tempo")
s.add(Arrow(otel, jg, color=BLUE), at="Jaeger")
s.add(Arrow(otel, tp, color=BLUE), at="Tempo")
s.add(Bubble(640, 580, "SkyWalking：Java 探针无侵入，一体化", w=440, color=PURPLE, tail=None, icon="🛰️"),
      at="SkyWalking")

# ---------------------------------------------------------------- 10. 工具表
s = v.scene("工具怎么选", "点名常见的工具")
s.say("汇总一下。指标用Prometheus加Grafana，几乎没有悬念。日志要强检索用ELK，要省钱用Loki。埋点用OpenTelemetry，链路存到Jaeger或Tempo；Java团队想无侵入，选SkyWalking。没人运维，就用云厂商的可观测平台。")
s.table(50, 130, [240, 220, 360, 360],
        ["工具", "管什么", "特点", "适合"],
        [["Prometheus", "指标", "拉模式，PromQL 强大", "几乎所有团队"],
         ["Grafana", "看板", "接几十种数据源", "几乎所有团队"],
         ["ELK", "日志", "全文检索最强，成本高", "复杂检索、审计"],
         ["Loki", "日志", "只索引标签，便宜", "已用 Grafana"],
         ["OpenTelemetry", "埋点标准", "厂商中立", "新项目首选"],
         ["Jaeger / Tempo", "链路存储", "开源，原生 OTLP", "多语言"],
         ["SkyWalking", "APM 一体化", "Java 探针无侵入", "国内 Java 团队"]],
        ats=["Prometheus", "Grafana", "ELK", "Loki", "OpenTelemetry", "Jaeger", "SkyWalking"], row_h=60, size=20)

# ---------------------------------------------------------------- 11. 按阶段
s = v.scene("不同阶段做到什么程度", "")
s.say("什么时候上什么？小面馆阶段，单体应用，用云厂商自带的主机监控加结构化日志就够了。拆成几个服务后，上Prometheus和Grafana，日志集中到Loki或ELK。")
s.tree({"q": (640, 160, "系统处在哪个阶段？", "q"),
        "a": (230, 340, "单体：主机监控 + 结构化日志", "a"),
        "b": (640, 340, "几个服务：Prometheus + 集中日志", "a"),
        "c": (1050, 340, "几十个服务：再加链路追踪", "a")},
       [("q", "a", "小面馆"), ("q", "b", "大餐厅"), ("q", "c", "连锁店")],
       ats=["什么时候", "小面馆", "拆成几个服务", None], w=370, h=70, size=20)
s.say("到了几十个微服务的连锁店阶段，再加上链路追踪。另外记住，告警要针对用户能感受到的症状，比如错误率和耗时，告警太多等于没有告警。")
s.add(Bubble(640, 520, "告警针对症状：错误率、耗时", w=420, color=RED, tail=None, icon="🚨"), at="症状")

# ---------------------------------------------------------------- 12. 总结
s = v.scene("一句话总结", "")
s.say("总结一下。指标是大屏，告诉你出事了；链路是流转单，告诉你慢在哪；日志是录像，告诉你发生了什么；三者靠traceId串起来。代码在仓库里，一条命令就能起整套环境，动手试一试。")
s.add(Emoji(190, 300, "📊", 110, float_amp=5), at="大屏")
s.add(Emoji(190, 470, "🧵", 110, float_amp=5), at="流转单")
s.bullets(320, 200, [("📊", "指标：Prometheus + Grafana，看 RED 和 P99"),
                     ("🧵", "链路：OpenTelemetry，找慢的那一步"),
                     ("📜", "日志：结构化 JSON，ELK 或 Loki"),
                     ("🔗", "traceId 串起三件套"),
                     ("💻", "docker compose up -d --build")],
          ats=["指标是大屏", "链路是流转单", "日志是录像", "串起来", "代码在仓库"], size=24, max_w=860, gap=80)

if __name__ == "__main__":
    v.main("../ch04-10-observability.mp4")
