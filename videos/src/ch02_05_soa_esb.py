"""
第 2 章第 5 节视频：SOA 与 ESB，大企业的总调度台

预览：python ch02_05_soa_esb.py --preview /tmp/p.png
生成：python ch02_05_soa_esb.py ../ch02-05-soa-esb.mp4
"""
from explainer import (AMBER, BLUE, GREEN, ORANGE, PINK, PURPLE, RED, TEAL, Arrow, Bars, Bubble, Card, Code, Emoji,
                       Flow, Mark, Node, Panel, Pulse, Text, Video)

v = Video("第 2 章 · 宏观架构", "2.5 SOA 与 ESB", accent=ORANGE, accent2=BLUE)

# ---------------------------------------------------------------- 片头
v.cover("SOA 与 ESB", "大企业的「总调度台」",
        "第二章第五节，SOA和ESB。从这一节开始，我们看多个程序之间怎么协作。",
        ["🏢", "☎️", "🔀", "📜"])

# ---------------------------------------------------------------- 1. 比喻
s = v.scene("先打个比方", "集团的总机")
s.say("连锁店做成了集团，采购、门店、财务各有各的系统。最开始，部门之间有事就直接打电话。")
pos = [(220, 220), (640, 180), (1060, 220), (330, 470), (950, 470)]
names = [("采购", "📦"), ("门店", "🏪"), ("财务", "💰"), ("会员", "👥"), ("物流", "🚚")]
deps = []
for k, ((x, y), (n, ic)) in enumerate(zip(pos, names)):
    deps.append(s.add(Node(x, y, n, ic, [AMBER, BLUE, GREEN, PURPLE, TEAL][k], w=150, h=110), at="各有各的系统"))
lines = []
for i in range(5):
    for j in range(i + 1, 5):
        lines.append(s.add(Arrow(deps[i], deps[j], color=RED, dashed=True, head=False), at="直接打电话"))
s.say("部门一多，每个人都要记一堆号码，说的格式还不一样，乱成一团。")
s.add(Emoji(640, 360, "🌀", 64, float_amp=4), at="乱成一团")
s.say("于是集团设了一个总机：大家只记总机，总机帮你转接、帮你翻译、每通电话都有记录。")
for el in lines:
    s.hide(el, at="设了一个总机")
hub = s.add(Node(640, 360, "总机", "☎️", ORANGE, w=170, h=120), at="设了一个总机")
for d in deps:
    s.add(Arrow(d, hub, color=ORANGE), at="只记总机")
s.say("可总机一忙线，全集团排队；总机一停电，全集团失联。这就是SOA加ESB。")
s.add(Pulse((640, 360, 190, 140), RED, duration=3.0), at="总机一忙线")
s.add(Card(640, 600, 560, 56, "总机忙线：全体排队 · 停电：全体失联", icon="⚠️", color=RED, size=20),
      at="全集团失联")

# ---------------------------------------------------------------- 2. 痛点
s = v.scene("痛点：点对点集成", "系统越多，线越多")
s.say("大公司里，订单、老ERP、会员、仓储、财务，系统之间点对点地互相调用。")
s.add(Card(330, 220, 480, 80, "5 个系统：最多 20 条线", icon="🕸️", color=AMBER, size=22), at="点对点")
s.add(Card(330, 330, 480, 80, "10 个系统：最多 90 条线", icon="🕸️", color=RED, size=22), at="互相调用")
s.say("更麻烦的是协议五花八门：老ERP只认XML，仓储每晚交换文件，财务读消息队列，新系统只会JSON。")
s.bullets(720, 200, [("📜", "老 ERP：SOAP / XML"), ("📁", "仓储：每晚 FTP 文件"), ("📬", "财务：消息队列"),
                     ("🆕", "新系统：REST / JSON")],
          ats=["只认XML", "交换文件", "消息队列", "只会JSON"], size=21, gap=72, max_w=500)
s.say("ERP换个机房，所有调用它的系统都得改配置。一笔订单失败，没人说得清卡在哪。")
s.add(Card(330, 480, 480, 70, "换个地址：所有调用方都要改", icon="🔧", color=RED, size=20), at="换个机房")
s.add(Card(330, 570, 480, 70, "出了问题：日志散在十几台机器", icon="🔍", color=RED, size=20), at="卡在哪")

# ---------------------------------------------------------------- 3. SOA 与 ESB
s = v.scene("SOA 和 ESB 是什么", "一个是思想，一个是手段")
s.say("SOA，面向服务的架构，是一种思想：把业务能力包装成服务，用标准的契约对外提供，让大家复用。")
s.add(Card(330, 200, 500, 90, "SOA：面向服务的架构", sub="思想：业务能力 → 服务 + 契约 + 复用", icon="💡",
           color=BLUE, size=22), at="面向服务的架构")
s.say("ESB，企业服务总线，是实现SOA最常见的手段：所有服务之间的调用，都经过这根总线。")
s.add(Card(330, 320, 500, 90, "ESB：企业服务总线", sub="手段：所有调用都经过它", icon="🚌", color=ORANGE,
           size=22), at="企业服务总线")
bus = s.add(Card(950, 380, 160, 300, "ESB", color=ORANGE, size=24), at="这根总线")
for k, (n, sub) in enumerate([("订单", "JSON"), ("会员", "SOAP"), ("财务", "MQ")]):
    a = s.add(Card(1150, 260 + k * 120, 150, 70, n, sub=sub, color=BLUE, size=19), at="所有服务之间")
    s.add(Arrow(a, bus), at="所有服务之间")
for k, (n, sub) in enumerate([("ERP", "XML"), ("仓储", "文件")]):
    a = s.add(Card(720, 320 + k * 130, 150, 70, n, sub=sub, color=TEAL, size=19), at="都经过")
    s.add(Arrow(bus, a), at="都经过")
s.say("记住，两者不是一回事。不用ESB也能做SOA，只是在那个年代，它们几乎总是一起出现。")
s.add(Bubble(330, 480, "SOA ≠ ESB", w=260, color=GREEN, icon="☝️"), at="不是一回事")

# ---------------------------------------------------------------- 4. 四件事
s = v.scene("ESB 的四件工作", "路由 · 转换 · 监控 · 治理")
s.say("ESB主要干四件事。第一，路由：调用方只说我要调哪个服务，总线查路由表决定转给谁。")
items = [("路由", "查路由表，决定转给谁", "🔀", BLUE), ("转换", "JSON 和 XML 互译，协议互通", "🔁", ORANGE),
         ("监控", "每次调用都有记录", "📊", GREEN), ("治理", "限流 · 鉴权 · 版本", "🚦", PURPLE)]
ats = ["路由", "转换", "监控", "治理"]
for k, (t, sub, ic, col) in enumerate(items):
    if k == 1:
        s.say("第二，转换：调用方说JSON，老系统只懂XML，总线负责来回翻译。")
    if k == 2:
        s.say("第三，监控：所有调用在一个地方记录。第四，治理：限流、鉴权、版本管理。")
    x = 340 + (k % 2) * 600
    y = 230 + (k // 2) * 170
    s.add(Card(x, y, 520, 120, t, sub=sub, icon=ic, color=col, size=26), at=ats[k])
s.say("很多产品还能做流程编排。但这也是最容易被滥用的地方，业务逻辑会悄悄流进总线。")
s.add(Card(640, 580, 760, 64, "编排：最容易把业务逻辑塞进总线", icon="⚠️", color=RED, size=20), at="滥用")

# ---------------------------------------------------------------- 5. 例子结构
s = v.scene("例子：订单通过总线调老 ERP", "三个独立的进程")
s.say("看范例。这次有三个独立的进程：只懂JSON的订单系统，只懂XML的老ERP，中间是总线。")
o = s.add(Node(200, 300, "订单系统", "🧾", BLUE, w=200, h=130, sub="只懂 JSON"), at="订单系统")
e = s.add(Node(1080, 300, "老 ERP", "🏚️", TEAL, w=200, h=130, sub="只懂 XML"), at="老ERP")
b = s.add(Node(640, 300, "总线", "🚌", ORANGE, w=200, h=130, sub="路由 · 翻译"), at="中间是总线")
a1 = s.add(Arrow(o, b, label="JSON"), at="中间是总线")
a2 = s.add(Arrow(b, e, label="XML"), at="中间是总线")
s.say("订单系统只说：我要调inventory点reserve。它不知道ERP的地址，也不写一行XML。")
s.add(Card(330, 490, 520, 64, '{"productId": 1, "quantity": 2}', icon="📨", color=BLUE, size=19), at="inventory")
s.add(Flow(a1, icon="📨", count=1, speed=0.5, size=8), at="inventory")
s.say("总线查路由表，把JSON翻译成XML发给ERP，再把XML结果翻译回来，顺手记一条日志。")
s.add(Card(950, 490, 560, 64, "<reserve><productId>1</productId>…", icon="📜", color=TEAL, size=18),
      at="翻译成XML")
s.add(Flow(a2, icon="📜", count=1, speed=0.5, size=8), at="翻译成XML")
s.add(Card(640, 590, 640, 56, "[bus] inventory.reserve  JSON→XML  200  206ms", icon="📊", color=GREEN, size=18),
      at="记一条日志")

# ---------------------------------------------------------------- 6. 补偿
s = v.scene("没有本地事务了", "只能靠补偿")
s.say("有个重要变化：库存在ERP的库里，订单在订单系统的库里，没法用一个本地事务包住。")
s.add(Node(330, 250, "订单库", "🗄️", BLUE, w=180, h=120), at="订单系统的库")
s.add(Node(950, 250, "ERP 库", "🗄️", TEAL, w=180, h=120), at="ERP的库")
s.add(Card(640, 250, 260, 64, "一个事务？", icon="❌", color=RED, size=21), at="没法用")
s.say("先扣了鼠标，再发现显示器不够，怎么办？只能再调一次释放，把鼠标还回去。这叫补偿。")
steps = [("扣鼠标 1 件", GREEN), ("显示器不够：409", RED), ("释放鼠标 1 件", AMBER)]
for k, (t, col) in enumerate(steps):
    s.add(Card(330 + k * 310, 430, 280, 70, t, color=col, size=20), at=["扣了鼠标", "显示器不够", "释放"][k])
s.add(Text(640, 520, "这叫补偿", 24, AMBER, bold=True), at="这叫补偿")
s.say("补偿本身也可能失败。从这一节开始，跨系统的一致性问题会一直伴随我们。")
s.add(Card(640, 590, 640, 56, "补偿失败 → 告警 + 人工处理", icon="🚨", color=RED, size=20), at="也可能失败")

# ---------------------------------------------------------------- 7. 改路由
s = v.scene("集中的好处，也是风险", "改一处，全公司生效")
s.say("ERP搬家了，只改总线上的一个地址，订单、门店、财务一行代码都不用动。")
b = s.add(Node(640, 300, "总线端点表", "📋", ORANGE, w=240, h=130, sub="erp → 新地址"), at="一个地址")
for k, n in enumerate(["订单", "门店", "财务"]):
    c = s.add(Card(200, 200 + k * 100, 170, 64, n, color=BLUE, size=20), at="订单、门店、财务")
    s.add(Arrow(c, b), at="订单、门店、财务")
s.add(Mark(200, 520, ok=True, size=50), at="不用动")
s.say("可反过来，地址填错一个字，所有调用方一起报错。范例里，下单马上返回五百零三。")
s.add(Card(1020, 300, 400, 90, "HTTP 503", sub="后端系统不可达：erp", icon="🚨", color=RED, size=22),
      at="填错一个字")
s.add(Pulse((640, 300, 260, 150), RED, duration=2.5), at="一起报错")
s.add(Text(1020, 430, "所有调用方一起出错", 22, RED), at="五百零三")

# ---------------------------------------------------------------- 8. 瓶颈
s = v.scene("集中的坏处一：瓶颈", "6 单同时到，总线只有 2 个工人")
s.say("再看性能。单独下一单要四百毫秒。六单同时来，总线只有两个工人，十二次调用排起长队。")
s.add(Bars(260, 230, [("单独 1 单", 400, GREEN), ("6 单 · 2 个工人", 1250, RED), ("6 单 · 10 个工人", 450, AMBER)],
           length=620, label_w=260, size=21, unit=" ms"), at="六单同时来")
s.say("总耗时一秒多。把工人调到十个，又降回四百多毫秒。")
s.say("总线的处理能力，就是全公司系统间调用的天花板。转换越复杂，天花板越低。")
s.add(Card(640, 560, 820, 70, "总线容量 = 全公司系统间调用的上限", icon="📉", color=RED, size=22), at="天花板")

# ---------------------------------------------------------------- 9. 单点
s = v.scene("集中的坏处二：单点故障", "总线一停，全部断开")
s.say("最后，我们把总线关掉。订单系统好好的，ERP也好好的，可它们之间谁也调不通谁。")
o = s.add(Node(220, 300, "订单系统", "🧾", BLUE, w=200, h=120), at="订单系统好好的")
e = s.add(Node(1060, 300, "老 ERP", "🏚️", TEAL, w=200, h=120), at="ERP也好好的")
b = s.add(Node(640, 300, "总线", "🔌", RED, w=200, h=120, sub="已停止"), at="把总线关掉")
s.add(Arrow(o, b, color=RED, dashed=True), at="调不通")
s.add(Arrow(b, e, color=RED, dashed=True), at="调不通")
s.add(Card(220, 460, 300, 64, "下单：503", icon="❌", color=RED, size=20), at="调不通")
s.say("绕过总线直接问ERP，它马上返回了商品信息。所以生产环境的总线必须做集群和高可用。")
s.add(Card(1060, 460, 340, 64, "直接问 ERP：200", icon="✅", color=GREEN, size=20), at="直接问ERP")
s.add(Card(640, 580, 680, 60, "总线 = 全公司的单点：必须集群 + 高可用", icon="🏗️", color=ORANGE, size=20),
      at="集群和高可用")

# ---------------------------------------------------------------- 10. SOA vs 微服务
s = v.scene("SOA 和微服务", "聪明的管道 vs 聪明的端点")
s.say("SOA和微服务有什么区别？一句很有名的话：SOA常常是聪明的管道，笨的端点。")
s.add(Text(330, 170, "SOA + ESB", 26, ORANGE, bold=True), at="SOA常常")
p1 = s.add(Card(330, 290, 420, 90, "聪明的管道", sub="路由 · 转换 · 编排都在总线上", icon="🧠", color=ORANGE, size=22),
           at="聪明的管道")
s.add(Card(330, 420, 420, 64, "端点：只管自己那点事", icon="📦", color=BLUE, size=19), at="笨的端点")
s.say("微服务反过来：聪明的端点，笨的管道。逻辑放回服务自己，中间只用简单的HTTP和消息传话。")
s.add(Text(950, 170, "微服务", 26, GREEN, bold=True), at="微服务反过来")
s.add(Card(950, 290, 420, 90, "聪明的端点", sub="逻辑在服务自己身上", icon="🧠", color=GREEN, size=22),
      at="聪明的端点")
s.add(Card(950, 420, 420, 64, "管道：HTTP · 消息队列", icon="🔗", color=TEAL, size=19), at="笨的管道")
s.say("SOA主要解决已有的系统怎么连起来，微服务主要解决一个大系统怎么拆开。")
s.add(Card(640, 560, 900, 70, "SOA：把已有系统连起来 · 微服务：把大系统拆开", icon="🎯", color=PURPLE, size=22),
      at="怎么连起来")

# ---------------------------------------------------------------- 11. 决策树
s = v.scene("今天还该不该用 ESB", "看你要连的是什么系统")
s.say("怎么选？如果系统都是自己新写的，用模块化单体或者微服务，不需要重型总线。")
s.tree({"q1": (640, 160, "多是不能改的老系统?", "q"),
        "ms": (260, 290, "模块化单体 / 微服务", "a"),
        "q2": (860, 290, "要连的系统超过五六个?", "q"),
        "lib": (580, 430, "点对点 + Camel 集成库", "n"),
        "q3": (1000, 430, "要集中审计、有集成团队?", "q"),
        "esb": (830, 570, "ESB，做好高可用", "a"),
        "mq": (1100, 570, "消息队列 + 适配器", "a")},
       [("q1", "ms", "否"), ("q1", "q2", "是"), ("q2", "lib", "否"), ("q2", "q3", "是"), ("q3", "esb", "是"),
        ("q3", "mq", "否")],
       order=["q1", "ms", "q2", "lib", "q3", "esb", "mq"],
       ats=["怎么选", "模块化单体", None, None, None, None, None], w=250, h=58, size=18)
s.say("如果要整合一大堆不能改的老系统，协议五花八门，还要集中审计，ESB仍然是合理的选择。")
s.say("用的话守住一条纪律：总线只做管道的事，不放业务规则。")

# ---------------------------------------------------------------- 12. 工具 + 总结
s = v.scene("相关产品", "ESB 与集成工具")
s.say("相关产品：开源的Apache Camel和Spring Integration，商业的MuleSoft，还有WSO2和IBM的集成产品。")
tools = [("Apache Camel", "🐫", ORANGE, "开源集成框架"), ("Spring Integration", "🍃", GREEN, "Spring 的集成模式"),
         ("MuleSoft", "🧩", BLUE, "商业集成平台"), ("WSO2", "🔷", PURPLE, "开源集成产品"),
         ("IBM App Connect", "🏢", TEAL, "大型企业常见"), ("API 网关 · MQ", "🚪", PINK, "今天的轻量替代")]
ats = ["Apache Camel", "Spring Integration", "MuleSoft", "WSO2", "IBM", "API网关"]
for k, (nm, ic, col, sub) in enumerate(tools):
    if k == 5:
        s.say("今天，ESB的职责常被拆给API网关、消息队列和链路追踪。")
    x = 230 + (k % 3) * 410
    y = 210 + (k // 3) * 140
    s.add(Card(x, y, 380, 104, nm, sub=sub, icon=ic, color=col, size=21), at=ats[k])
s.say("记住一句话：总线让连接变简单，也让风险变集中。")
s.add(Card(640, 560, 900, 80, "总线让连接变简单 · 也让风险变集中", icon="🎯", color=ORANGE, size=25),
      at="记住一句话")

if __name__ == "__main__":
    v.main("../ch02-05-soa-esb.mp4")
