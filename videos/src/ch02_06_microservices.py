"""
第 2 章第 6 节视频：微服务，连锁餐厅的分工协作（约 4 分钟）

预览：python ch02_06_microservices.py --preview /tmp/p.png
生成：python ch02_06_microservices.py ../ch02-06-microservices.mp4
"""
from explainer import (AMBER, BLUE, GREEN, MUTED, ORANGE, PINK, PURPLE, RED, TEAL, Arrow, Bubble, Card, Code,
                       Emoji, Flow, Mark, Node, Panel, Pulse, Text, Video)


def C(*a, **k):
    """卡片：副标题字号统一放大到 17，保证看得清"""
    k.setdefault("sub_size", 17)
    return Card(*a, **k)


def N(x, y, label, icon="", color=BLUE, w=170, h=140, sub="", size=24):
    """架构图节点（图标在上，名字在下），副标题字号 16"""
    return Card(x, y, w, h, label, sub, icon, color, layout="col", size=size, sub_size=16)


v = Video("第 2 章 · 宏观架构", "2.6 微服务", accent=TEAL, accent2=BLUE)

# ---------------------------------------------------------------- 片头
v.cover("微服务", "连锁餐厅的分工协作",
        "这一节讲微服务。它是很多人心目中最高级的架构，但也是最容易用错的架构。我们看看它到底解决什么问题，又要付出什么代价。",
        ["🏪", "🍜", "🧋", "🍢"])

# ---------------------------------------------------------------- 1. 比喻
s = v.scene("先打个比方", "从一个大厨房，到一条美食街")
s.say("小面馆生意越做越大，老板开起了美食城。面点、饮品、烧烤，各开一家独立的店。")
shop1 = s.add(N(560, 290, "面点店", "🍜", BLUE, w=190, h=140), at="面点")
shop2 = s.add(N(820, 290, "饮品店", "🧋", PINK, w=190, h=140), at="饮品")
shop3 = s.add(N(1080, 290, "烧烤店", "🍢", ORANGE, w=190, h=140), at="烧烤")
s.say("每家店有自己的厨房、自己的冷库、自己的店员。想什么时候装修，自己说了算，不用等别的店停业。")
for i, (shop, col) in enumerate([(shop1, BLUE), (shop2, PINK), (shop3, ORANGE)]):
    fr = s.add(C(560 + i * 260, 455, 180, 58, "自己的冷库", icon="🧊", color=col, size=19), at="冷库")
    s.add(Arrow(shop, fr, color=col, width=2.5), at="冷库")
s.add(Text(820, 525, "独立数据　·　独立团队　·　独立装修", 22, MUTED), at="自己说了算")
s.say("门口有一个总服务台，把客人引到对应的店。")
cust = s.add(Emoji(110, 290, "🧑", 70, float_amp=3), at="门口")
desk = s.add(N(280, 290, "总服务台", "🛎️", TEAL, w=170, h=140), at="总服务台")
a0 = s.add(Arrow(cust, desk, color=TEAL), at="总服务台")
s.add(Flow(a0, color=TEAL, count=2), at="引到")
ad = s.add(Arrow(desk, shop1, color=TEAL, curve=-0.0), at="对应的店")
s.add(Flow(ad, color=TEAL, count=2), at="对应的店")
s.say("客人点了一份烤串加奶茶的套餐，烧烤店就得打电话给饮品店下单。电话可能占线，可能没人接，对方还可能说，珍珠卖完了。")
call = s.add(Arrow((1050, 215), (850, 215), color=AMBER, curve=0.55, dashed=True), at="打电话")
s.add(Text(950, 142, "打电话下单", 20, AMBER), at="打电话")
s.add(Flow(call, color=AMBER, count=1, speed=0.45, icon="📞", size=9), at="打电话")
s.add(Bubble(820, 585, "珍珠卖完了！", w=220, color=PINK, icon="🧋", tail="up"), at="珍珠")
s.add(Bubble(1080, 585, "电话没人接…", w=220, color=AMBER, icon="☎️", tail="up"), at="没人接")

# ---------------------------------------------------------------- 2. 对应到软件
s = v.scene("对应到软件里", "微服务的三个关键词")
s.say("对应到软件里，每家店就是一个服务，比如订单服务、库存服务。总服务台叫做 API 网关，打电话就是服务之间的网络调用。")
rows = [("🏪", "一家店", "一个服务（订单服务、库存服务）", BLUE),
        ("🧊", "自己的冷库", "自己的数据库", TEAL),
        ("🛎️", "总服务台", "API 网关", PURPLE),
        ("📞", "店和店打电话", "网络调用：HTTP、gRPC、消息", AMBER)]
for i, (ic, a, b, col) in enumerate(rows):
    y = 170 + i * 66
    s.add(C(300, y, 300, 54, a, icon=ic, color=col, size=21), at=["每家店", "每家店", "总服务台", "打电话"][i])
    s.add(Text(480, y, "→", 28, MUTED), at=["服务", "服务", "网关", "网络调用"][i])
    s.add(C(790, y, 560, 54, b, color=col, size=21), at=["订单服务", "订单服务", "网关", "网络调用"][i])
s.say("真正的微服务有三个关键词：按业务拆，独立部署，独立数据。少一个，都不算。")
k1 = s.add(C(260, 500, 330, 90, "按业务拆", "订单、库存、支付", "🧩", GREEN, size=24), at="按业务拆")
k2 = s.add(C(640, 500, 330, 90, "独立部署", "只发布我，别人不用动", "🚀", GREEN, size=24), at="独立部署")
k3 = s.add(C(1020, 500, 330, 90, "独立数据", "别人不能进我的库", "🔒", GREEN, size=24), at="独立数据")
s.add(Pulse(k3, color=AMBER, duration=2.5), at="少一个")

# ---------------------------------------------------------------- 3. 痛点
s = v.scene("它解决什么问题", "大单体的四种痛")
s.say("为什么要拆？想象一个八十人的团队，守着一个两百万行代码的单体。")
mono = s.add(Panel(290, 370, 420, 400, "一个大单体", RED), at="单体")
mods = [("商品", "📦"), ("订单", "🧾"), ("支付", "💳"), ("推荐", "✨"), ("库存", "🏬"), ("用户", "👤")]
for i, (n, ic) in enumerate(mods):
    s.add(C(185 + (i % 2) * 210, 250 + (i // 2) * 110, 180, 80, n, icon=ic, color=RED, size=22), at="两百万行")
s.say("第一，一个人改代码，所有人等发布。第二，推荐模块内存泄漏，下单和支付跟着一起挂。")
s.bullets(560, 200, [("⏳", "改一行，排队等一周发布"), ("💥", "一处崩溃，全站一起挂")],
          ats=["所有人等发布", "一起挂"], size=24, max_w=640, gap=74)
boom = s.add(Emoji(395, 470, "💥", 64), at="内存泄漏")
s.say("第三，只有商品详情忙，却只能整个系统一起扩容。第四，技术栈被锁死，想升级谁也不敢动。")
s.bullets(560, 348, [("📈", "一块忙，只能整体扩容"), ("🔒", "技术栈锁死，不敢升级")],
          ats=["整个系统", "锁死"], size=24, max_w=640, gap=74)
s.say("微服务主要解决的，是人多了互相拖累，和负载差别太大这两类问题。")
s.add(C(880, 560, 640, 64, "解决「人」和「规模」的问题", icon="🎯", color=GREEN, size=24), at="人多了")

# ---------------------------------------------------------------- 4. 架构图
s = v.scene("拆开以后长什么样", "网关 + 订单服务 + 库存服务")
s.say("我们把下单拆成三个程序。用户的请求先到网关，网关按路径，转给订单服务。")
user = s.add(Emoji(90, 280, "🧑‍💻", 64, float_amp=3), at="用户")
gw = s.add(N(280, 280, "API 网关", "🛎️", PURPLE, w=190, h=150, sub="Spring Cloud Gateway"), at="网关")
od = s.add(N(620, 280, "订单服务", "🧾", BLUE, w=190, h=150, sub=":8081"), at="订单服务")
a1 = s.add(Arrow(user, gw, color=PURPLE), at="先到网关")
s.add(Flow(a1, color=PURPLE, count=2), at="先到网关")
a2 = s.add(Arrow(gw, od, color=BLUE, label="/api/orders"), at="按路径")
s.add(Flow(a2, color=BLUE, count=2), at="转给")
s.say("订单服务通过 HTTP，调用库存服务预留库存。它不能直接去读库存的数据库，只能打电话问。")
inv = s.add(N(980, 280, "库存服务", "🏬", TEAL, w=190, h=150, sub=":8082"), at="库存服务")
a3 = s.add(Arrow(od, inv, color=TEAL, label="HTTP 预留库存"), at="HTTP")
s.add(Flow(a3, color=AMBER, count=2), at="预留库存")
s.say("两个服务各有一台数据库。订单库里没有库存表，库存库里也没有订单表。")
db1 = s.add(N(620, 500, "order_db", "🗄️", BLUE, w=180, h=110), at="各有一台")
db2 = s.add(N(980, 500, "inventory_db", "🗄️", TEAL, w=200, h=110), at="各有一台")
s.add(Arrow(od, db1, color=BLUE), at="订单库")
s.add(Arrow(inv, db2, color=TEAL), at="库存库")
s.add(Arrow(od, db2, color=RED, dashed=True, label="不许直连"), at="也没有")
s.add(Mark(820, 455, ok=False, size=46), at="也没有")
s.say("网关还会给每个请求编一个号，一路传下去。出了问题，靠这个编号，把三个服务的日志串起来。")
s.add(Bubble(280, 470, "X-Request-Id: f448aba1", w=280, color=PURPLE, icon="🏷️", tail="up"), at="编一个号")

# ---------------------------------------------------------------- 5. Java 代码
s = v.scene("关键代码：下单", "Java · OrderService")
s.say("看订单服务的下单代码。第一步，远程调用库存服务，预留库存。")
code = s.add(Code(60, 130, 760, 470, """reserved = inventory.reserve(rid, orderRef, pid, qty);
// 第 1 步：远程调用，可能成功、被拒、超时

try {
    // 第 2 步：存自己的订单表
    jdbc.sql("INSERT INTO orders ...")
        .params(orderRef, userId, pid, name, qty)
        .update();
} catch (RuntimeException e) {
    // 第 3 步：补偿，把预留的库存还回去
    inventory.release(rid, orderRef);
    throw new ApiException(500, "下单失败，已释放库存");
}""", "java", "OrderService.java", size=18, type_speed=60), at="下单代码")
s.focus(code, [1, 2], at="第一步")
s.say("第二步，把订单存进订单服务自己的数据库。")
s.focus(code, [4, 5, 6, 7, 8], at="第二步")
s.say("单体里，这两步包在一个数据库事务里。现在它们在两个数据库，没有事务能包住。所以保存失败时，要自己调用释放库存，这叫补偿。")
s.focus(code, [9, 10, 11, 12, 13], at="补偿")
s.add(C(1040, 230, 380, 110, "单体：一个事务", "@Transactional 自动回滚", "🔁", GREEN, size=23), at="单体里")
s.add(C(1040, 380, 380, 110, "微服务：两个数据库", "没有事务能包住", "✂️", RED, size=23), at="两个数据库")
s.add(C(1040, 530, 380, 90, "自己写补偿", icon="🩹", color=AMBER, size=24), at="补偿")

# ---------------------------------------------------------------- 6. 超时 = 不知道（Python）
s = v.scene("新问题：超时等于不知道", "Python · 调用库存服务")
s.say("网络调用有三种结果：成功，失败，还有不知道。Python 版的客户端，一定要设超时。")
pc = s.add(Code(60, 130, 650, 330, """http = httpx.Client(base_url=INVENTORY_URL,
                    timeout=2.0)   # 一定要设超时

def call_inventory(path, rid, body):
    try:
        resp = http.post(path, json=body)
    except httpx.TransportError as e:
        raise Unavailable("库存服务没有响应")
    if 400 <= resp.status_code < 500:
        raise Rejected(resp.json()["detail"])
    return resp.json()""", "python", "order_service/main.py", size=17, type_speed=70), at="Python")
s.focus(pc, [1, 2], at="超时")
s.say("我们让库存服务每次慢三秒。订单服务等了两秒就放弃，告诉用户稍后再试。")
s.focus(pc, [7, 8], at="放弃")
lane1 = s.add(C(990, 180, 460, 70, "订单服务：等 2 秒，放弃，返回 503", icon="⏱️", color=BLUE, size=19), at="等了两秒")
lane2 = s.add(C(990, 290, 460, 70, "库存服务：第 3 秒，预留成功了", icon="🐢", color=TEAL, size=19), at="稍后再试")
s.say("可是库存服务在第三秒其实做完了预留。结果是，库存被占了一件，却没有订单。")
s.add(Bubble(990, 420, "占了库存，却没有订单！", w=380, color=RED, icon="😱"), at="没有订单")
s.say("所以超时不等于失败，超时等于不知道。对策是：接口做成幂等，预留设过期时间，再加一个定时对账。")
s.bullets(150, 510, [("🔁", "幂等"), ("⏳", "预留会过期"), ("🧮", "定时对账")], ats=["幂等", "过期时间", "对账"],
          size=22, max_w=200, gap=46)
s.add(Text(990, 540, "超时 ≠ 失败　　超时 = 不知道", 30, AMBER, bold=True), at="超时等于不知道")

# ---------------------------------------------------------------- 7. 八种新麻烦
s = v.scene("拆开的代价", "单体里不存在的麻烦")
s.say("超时只是其中之一。拆开之后，还会遇到这些单体里根本不存在的麻烦。")
s.table(70, 140, [230, 290, 300, 320], ["问题", "单体里", "微服务里", "对策"], [
    ["调用失败", "方法调用", "成功、失败、不知道", "超时、幂等、对账"],
    ["级联故障", "要挂一起挂", "一个慢，拖垮一串", "熔断、限流、降级"],
    ["事务", "一个注解搞定", "跨库没有事务", "补偿、Saga、TCC"],
    ["联表查询", "一条 SQL", "不能 JOIN", "冗余、专门的查询库"],
    ["排查问题", "看一个日志", "日志散落各处", "链路追踪"],
    ["运维", "一套", "N 套", "Docker、Kubernetes"],
], ats=["超时", "拆开", "麻烦", "麻烦", "麻烦", "麻烦"], row_h=58, size=20)
s.say("一个服务变慢，调用它的服务线程被占满，也跟着变慢，一路传上去，这叫雪崩。熔断就像保险丝，对方出错太多，就先断开一会儿。")
s.add(Pulse((640, 140 + 58 * 2 + 29, 570, 29), color=RED, duration=3), at="雪崩")
s.say("这张表就是微服务的价格单。选它之前，先确认你付得起。")
s.add(C(640, 590, 520, 56, "这张表 = 微服务的价格单", icon="🏷️", color=AMBER, size=22), at="价格单")

# ---------------------------------------------------------------- 8. 对比表
s = v.scene("优点和代价", "和单体、模块化单体比一比")
s.say("和单体、模块化单体放在一起比。微服务的优点，全在团队自治、独立发布、故障隔离和独立扩容上。")
s.table(110, 140, [260, 220, 260, 220], ["维度", "单体", "模块化单体", "微服务"], [
    ["开发起步", "✅", "✅", "❌"],
    ["独立发布", "❌", "⚠️", "✅"],
    ["故障隔离", "❌", "❌", "✅"],
    ["独立扩容", "❌", "❌", "✅"],
    ["数据一致", "✅", "✅", "❌"],
    ["排查和运维", "✅", "✅", "❌"],
], ats=["比", "独立发布", "故障隔离", "独立扩容", None, None], row_h=60, size=22, highlight_col=3)
s.say("代价全在技术复杂度上。所以有一句话说，微服务是用技术复杂度，去换组织效率。")
s.add(C(640, 590, 700, 56, "用技术复杂度，换组织效率", icon="⚖️", color=TEAL, size=24), at="换组织效率")

# ---------------------------------------------------------------- 9. 什么时候选
s = v.scene("什么时候选", "先问人，再问边界，最后问底子")
s.say("什么时候该上微服务？先问团队，超过二三十人吗？没有的话，单体或模块化单体就够了。"
      "再问业务边界清楚吗，大部分需求只改一个模块吗？最后问，有没有自动化部署、监控和链路追踪。三个都是，才值得拆。")
s.tree({
    "q1": (640, 160, "超过 20 到 30 人？", "q"),
    "a1": (250, 300, "单体 / 模块化单体", "a"),
    "q2": (860, 300, "业务边界清楚？", "q"),
    "a2": (600, 440, "先做模块化单体", "x"),
    "q3": (1040, 440, "有 CI/CD 和监控？", "q"),
    "a3": (800, 570, "先补基础设施", "x"),
    "a4": (1110, 570, "上微服务，逐步拆", "a"),
}, [("q1", "a1", "否"), ("q1", "q2", "是"), ("q2", "a2", "否"), ("q2", "q3", "是"), ("q3", "a3", "否"),
    ("q3", "a4", "是")],
    ats=["先问团队", "单体或模块化单体", "业务边界", "大部分需求", "监控和链路追踪", "链路追踪", "值得拆"],
    w=240, h=58, size=19)

# ---------------------------------------------------------------- 10. 工具点名
s = v.scene("微服务全家桶", "每个工具管一件事")
s.say("最后点一下工具。入口用 Spring Cloud Gateway，服务的地址和配置放在 Nacos，服务之间用 Open Feign 或者 G R P C 调用。")
tools = [
    ("🛎️", "网关", "Spring Cloud Gateway / Kong", PURPLE, "Spring Cloud Gateway"),
    ("📒", "注册与配置", "Nacos / Consul", BLUE, "Nacos"),
    ("📞", "服务调用", "OpenFeign / gRPC", TEAL, "Open Feign"),
    ("🧯", "熔断限流", "Sentinel / Resilience4j", RED, "Sentinel"),
    ("🧾", "分布式事务", "Seata", AMBER, "Seata"),
    ("📨", "消息", "Kafka / RabbitMQ", ORANGE, "Kafka"),
    ("🔍", "链路追踪", "SkyWalking / OpenTelemetry", GREEN, "Sky Walking"),
    ("☸️", "部署", "Docker / Kubernetes", PINK, "Kubernetes"),
]
s.say("对方挂了用 Sentinel 熔断，跨服务的事务用 Seata，异步通知用 Kafka，排查问题用 Sky Walking 做链路追踪，部署交给 Kubernetes。")
for i, (ic, t, sub, col, word) in enumerate(tools):
    x = 190 + (i % 4) * 300
    y = 260 + (i // 4) * 210
    s.beats[0 if i < 3 else 1].adds.append((C(x, y, 270, 175, t, sub, ic, col, layout="col", size=23,
                                                 sub_size=17), word))

# ---------------------------------------------------------------- 11. 总结
s = v.scene("一句话总结")
s.say("微服务不是更高级的单体，而是一笔交易：用网络、一致性和运维的麻烦，换团队的独立和系统的弹性。")
s.add(Emoji(640, 230, "⚖️", 110, float_amp=4), at="交易")
s.add(Text(640, 360, "微服务 = 用技术复杂度换组织效率", 36, TEAL, bold=True), at="交易")
s.say("团队小、边界不清、没有基础设施，就先做模块化单体。真到了需要的时候，再用绞杀者模式一块一块拆出来。代码在仓库里，自己跑一跑。")
s.add(C(400, 500, 420, 90, "小团队：模块化单体", icon="🏠", color=GREEN, size=24), at="模块化单体")
s.add(C(880, 500, 420, 90, "需要时：逐块拆出", "绞杀者模式 · 2.10", "🌿", BLUE, size=24), at="绞杀者")

if __name__ == "__main__":
    v.main("../ch02-06-microservices.mp4")
