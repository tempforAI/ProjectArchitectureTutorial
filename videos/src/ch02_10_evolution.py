"""
第 2 章第 10 节视频：演进路线，什么信号出现时，才值得从单体走向微服务（约 4 分钟）

预览：python ch02_10_evolution.py --preview /tmp/p.png
生成：python ch02_10_evolution.py ../ch02-10-evolution.mp4
"""
from explainer import (AMBER, BLUE, GREEN, MUTED, ORANGE, PINK, PURPLE, RED, TEAL, Arrow, Bars, Bubble, Card, Code,
                       Emoji, Flow, Mark, Panel, Pulse, Text, Video)


def C(*a, **k):
    """卡片：副标题字号统一放大到 17，保证看得清"""
    k.setdefault("sub_size", 17)
    return Card(*a, **k)


def N(x, y, label, icon="", color=BLUE, w=170, h=150, sub="", size=24):
    """架构图节点（图标在上，名字在下）"""
    return Card(x, y, w, h, label, sub, icon, color, layout="col", size=size, sub_size=16)


v = Video("第 2 章 · 宏观架构", "2.10 演进路线", accent=GREEN, accent2=AMBER)

# ---------------------------------------------------------------- 片头
v.cover("演进路线", "什么信号出现时，才值得从单体走向微服务",
        "这一节回答一个很实际的问题：我的系统是个单体，到底什么时候该拆？拆的时候怎么拆，才不会翻车？",
        ["🌱", "🍜", "🏪", "🏬"])

# ---------------------------------------------------------------- 1. 比喻
s = v.scene("先打个比方", "一家面馆怎么长成连锁店")
s.say("第一年是夫妻店，一个厨房什么都做，这就是单体。第二年雇了三个厨师，老板没急着开分店，而是先把厨房分成几个灶台。")
stages = [("夫妻店", "单体", "🍜", BLUE, "夫妻店"),
          ("分灶台", "模块化单体", "🍳", TEAL, "分成几个灶台"),
          ("外卖单独做", "拆出一个服务", "🛵", AMBER, "外卖"),
          ("连锁店", "微服务", "🏬", GREEN, "十家连锁店")]
nodes = []
for i, (t, sub, ic, col, at) in enumerate(stages):
    nodes.append(N(170 + i * 313, 260, t, ic, col, w=230, h=160, sub=sub, size=24))
s.add(nodes[0], at="夫妻店")
s.add(nodes[1], at="分成几个灶台")
s.add(Arrow(nodes[0], nodes[1], color=TEAL), at="分成几个灶台")
s.say("第三年外卖火了，和堂食抢厨师。老板只把外卖拆出去，堂食一点没动。第五年开了十家连锁店，前提是有店长、有物流、有总部监控。")
s.add(nodes[2], at="外卖火了")
s.add(Arrow(nodes[1], nodes[2], color=AMBER), at="只把外卖拆出去")
s.add(nodes[3], at="十家连锁店")
s.add(Arrow(nodes[2], nodes[3], color=GREEN), at="十家连锁店")
s.add(C(640, 490, 760, 66, "先有具体的痛 · 再有管分店的能力 · 一次只动一块", icon="🔑", color=AMBER, size=22),
      at="前提是")
s.say("后来两家分店客流少，又合并成一家。拆错了就合回来，这也是演进。")
s.add(Arrow(nodes[3], nodes[1], color=PINK, curve=-0.8, dashed=True, label="合并回来"), at="合并成一家")
s.add(Bubble(640, 580, "演进可以往回走", w=300, color=PINK, icon="↩️", tail=None), at="合回来")

# ---------------------------------------------------------------- 2. 全章地图
s = v.scene("把 2.1 到 2.9 摆到一张图上", "主干是台阶，旁边是工具")
s.say("把这一章串起来：主干是一级一级的台阶，单体，分层，模块化单体，拆一个试点，最后才是微服务。")
trunk = [("2.1 单体", "", BLUE, "单体"), ("2.2 分层", "", BLUE, "分层"),
         ("2.3 模块化单体", "内部可用 2.4 六边形", TEAL, "模块化单体"),
         ("拆一个试点", "绞杀者模式", AMBER, "拆一个试点"), ("2.6 微服务", "2.5 SOA 是前身", GREEN, "微服务")]
tn = []
for i, (t, sub, col, at) in enumerate(trunk):
    el = s.add(C(150 + i * 245, 220, 215, 92, t, sub, color=col, size=21), at=at)
    if tn:
        s.add(Arrow(tn[-1], el, color=col), at=at)
    tn.append(el)
s.say("事件驱动、C Q R S、Serverless 不是台阶，是工具，哪一级都能局部使用，不用等到微服务。跳级是最常见的翻车原因。")
s.add(Panel(640, 450, 1000, 180, "工具：哪一级都能局部用", PURPLE, dashed=True), at="是工具")
for i, (t, sub, ic, col, at) in enumerate([("2.7 事件驱动", "模块或服务之间解耦", "📣", PURPLE, "事件驱动"),
                                           ("2.8 CQRS", "读多写少的某个模块", "📒", PINK, "C Q R S"),
                                           ("2.9 Serverless", "定时、异步等边角", "⚡", ORANGE, "Serverless")]):
    s.add(C(330 + i * 310, 465, 280, 92, t, sub, ic, col, size=21), at=at)
s.add(Pulse(tn[0], color=RED, duration=2.0), at="跳级")
s.add(Pulse(tn[4], color=RED, duration=2.0), at="翻车")

# ---------------------------------------------------------------- 3. 真信号和假信号
s = v.scene("该不该拆：真信号和假信号", "能不能指着一个数字说")
s.say("真信号的根源，都是多个团队、多种需求挤在一个部署单元里。比如每月好几次发布被别人拖累，大促时搜索流量是后台的几十倍，四个小组挤在一个仓库里，支付还要合规隔离。")
s.add(Panel(330, 370, 560, 420, "真信号", GREEN), at="真信号")
s.bullets(85, 220, [("🚦", "发布互相拖累，每月 6 次"), ("📈", "流量差异大，40 倍"), ("👥", "4 个小组挤一个仓库"),
                    ("🔒", "支付要合规隔离")],
          ats=["发布被别人拖累", "流量是后台的几十倍", "四个小组", "合规隔离"], size=22, max_w=500, gap=62)
s.say("假信号听起来很有道理：微服务是趋势，代码太乱拆开就清楚，性能不行上微服务，以后肯定会很大。可乱代码拆开还是乱，网络调用多了只会更慢。")
s.add(Panel(950, 370, 560, 420, "假信号", RED), at="假信号")
s.bullets(705, 220, [("🔥", "微服务是趋势"), ("🍝", "代码太乱，拆开就清楚"), ("🐢", "性能不行，上微服务"),
                     ("🔮", "以后肯定会很大")],
          ats=["微服务是趋势", "代码太乱", "性能不行", "以后肯定会很大"], size=22, max_w=500, gap=62)

# ---------------------------------------------------------------- 4. 地基
s = v.scene("光有痛还不够", "拆之前要先打好地基")
s.say("光痛还不够，你还得承受得起微服务的代价。拆之前至少要有四样东西：自动化发布流水线，日志和链路追踪，容器化部署，清楚的模块边界。")
found = [("CI/CD 流水线", "十个服务不能手工发", "🚀", BLUE, "自动化发布"),
         ("日志与链路追踪", "SkyWalking · OpenTelemetry", "🔍", PURPLE, "链路追踪"),
         ("容器化部署", "Docker · Kubernetes", "📦", TEAL, "容器化"),
         ("清楚的模块边界", "先做 2.3 模块化单体", "🧱", GREEN, "模块边界")]
for i, (t, sub, ic, col, at) in enumerate(found):
    s.add(C(270 + (i % 2) * 420, 230 + (i // 2) * 130, 390, 105, t, sub, ic, col, size=23), at=at)
s.say("边界不清就拆，会得到分布式单体：代码分成了五个服务，但改一个需求五个都要改，还得一起发布。单体和微服务的缺点，它全占了。")
s.add(C(1090, 295, 280, 150, "分布式单体", "改一处 = 改五个服务", "🕸️", RED, layout="col", size=25),
      at="分布式单体")
s.add(Bubble(640, 540, "单体的缺点 + 微服务的缺点", w=460, color=RED, icon="⚠️", tail=None), at="全占了")

# ---------------------------------------------------------------- 5. 打分器
s = v.scene("打分器：压力和准备度", "Python · evolution_signals.py")
s.say("配套代码把这些信号变成两个分数。拆分压力，看单体让你有多痛；准备度，看你能不能承受代价。注意顺序，先问痛不痛。")
code = s.add(Code(60, 130, 760, 450, """PRESSURE_LOW, PRESSURE_HIGH = 35, 60
READY = 65

def verdict(pressure, readiness):
    if pressure < PRESSURE_LOW:     # 不痛就不拆
        return "保持单体"
    if pressure < PRESSURE_HIGH:    # 有点痛
        if readiness < READY:
            return "模块化单体 + 补地基"
        return "模块化单体，试点拆一个"
    if readiness < READY:           # 很痛，地基没打好
        return "先补地基，再拆"
    return "可以渐进拆分\"""", "python", "evolution_signals.py（节选）", size=18, type_speed=70), at="两个分数")
s.focus(code, [4, 5, 6], at="先问痛不痛")
qc = [s.add(C(1060, 200, 380, 90, "不痛", "准备度再高也不拆", "😌", BLUE, size=23), at="先问痛不痛")]
s.say("不痛，准备度再高也不拆。很痛但地基没打好，先补地基。又痛又准备好了，才渐进拆分。")
s.focus(code, [11, 12, 13], at="很痛但地基")
qc.append(s.add(C(1060, 320, 380, 90, "很痛，地基差", "先补地基，再拆", "🧱", ORANGE, size=23), at="很痛但地基"))
qc.append(s.add(C(1060, 440, 380, 90, "很痛，准备好", "渐进拆分", "✅", GREEN, size=23), at="渐进拆分"))

# ---------------------------------------------------------------- 6. 体检结果
s = v.scene("给三个电商团队做体检", "同一把尺子，三个结论")
s.say("用它给三个电商团队做体检。起步期团队不痛，保持单体。成长期团队压力九十三，准备度只有五十八，缺链路追踪和容器化，先补地基。大型团队两项都满分，可以渐进拆分。")
s.table(80, 140, [440, 150, 160, 340], ["团队", "压力", "准备度", "结论"], [
    ["起步期：6 人", "0", "20", "保持单体"],
    ["成长期：28 人，4 个小组", "93", "58", "先补地基，再拆"],
    ["大型：90 人，平台齐全", "100", "100", "可以渐进拆分"],
], ats=["起步期团队", "成长期团队", "大型团队"], row_h=58, size=21, highlight_col=3)
s.say("它还给模块排了序：搜索流量最大，只依赖商品，排第一。商品被四个模块依赖，拆了影响最大，往后放。")
s.add(Bars(110, 410, [("搜索", 86, GREEN), ("支付", 38, TEAL), ("商品", 37, AMBER), ("后台", 15, MUTED)],
           max_value=100, length=440, bar_h=30, gap=46, size=20, unit=" 分", label_w=90), at="排了序")
s.add(C(1000, 480, 420, 100, "商品：被 4 个模块依赖", "拆出去全变网络调用，往后放", "🕸️", AMBER, size=22),
      at="往后放")

# ---------------------------------------------------------------- 6. 绞杀者模式
s = v.scene("绞杀者模式", "系统一直在线，一次搬一块")
s.say("决定拆了，千万别停下来重写。用绞杀者模式：先在单体前面放一个网关，所有请求原样转给单体。")
u = s.add(Emoji(70, 330, "🧑‍💻", 54), at="网关")
gw = s.add(C(260, 330, 210, 90, "网关", "Spring Cloud Gateway", "🚪", BLUE, size=22), at="网关")
s.add(Arrow(u, gw, color=BLUE), at="网关")
s.add(Panel(700, 250, 380, 250, "老单体", MUTED), at="单体")
s.add(C(700, 200, 300, 56, "订单 · 商品 · 用户", color=BLUE, size=20), at="单体")
old_search = s.add(C(700, 290, 300, 56, "搜索（老代码）", color=ORANGE, size=20), at="单体")
a_old = s.add(Arrow(gw, (510, 250), color=MUTED, label="100%"), at="原样转给单体")
s.add(Flow(a_old, color=MUTED, count=2, speed=0.6), at="原样转给单体")
s.say("新的搜索服务上线以后，网关先切百分之十的流量过去，观察错误率。没问题就五十，再到一百，出问题随时切回去。")
new = s.add(N(700, 500, "搜索服务（新）", "🔎", GREEN, w=300, h=120, sub="自己的库 · 自己发布", size=22),
            at="新的搜索服务")
s.hide(a_old, at="百分之十")
a90 = s.add(Arrow(gw, (510, 250), color=MUTED, label="90%"), at="百分之十")
a10 = s.add(Arrow(gw, (550, 500), color=GREEN, label="10%"), at="百分之十")
s.add(Flow(a10, color=GREEN, count=1, speed=0.5), at="百分之十")
s.hide(a90, at="再到一百")
s.hide(a10, at="再到一百")
s.add(Arrow(gw, (510, 250), color=MUTED, label="其他请求"), at="再到一百")
a100 = s.add(Arrow(gw, (550, 500), color=GREEN, label="搜索 100%"), at="再到一百")
s.add(Flow(a100, color=GREEN, count=3, speed=0.6), at="再到一百")
s.say("稳定运行一两周，删掉单体里的老代码，再开始下一个。就像绞杀榕，慢慢长成一棵新树，老树始终活着。")
s.add(Mark(700, 290, ok=False, size=44), at="删掉")
s.hide(old_search, at="再开始下一个")
s.add(C(1110, 330, 260, 170, "权重放 Nacos", "改配置调比例", "⚖️", AMBER, layout="col", size=22),
      at="绞杀榕")

# ---------------------------------------------------------------- 7. 抽象分支
s = v.scene("单体内部的调用怎么切", "Java · 抽象分支 + 开关")
s.say("网关只能截住外面来的请求。单体内部，订单调库存，就用抽象分支：先抽一个接口，老实现直接调本地，新实现用 OpenFeign 调远程。")
jc = s.add(Code(60, 130, 740, 460, """public interface InventoryPort {
    void reserve(long productId, int qty);
}
// 老实现：单体内直接调用
class LocalInventory implements InventoryPort { ... }
// 新实现：OpenFeign 调库存服务
class RemoteInventory implements InventoryPort { ... }

@Primary @Component
class SwitchingInventory implements InventoryPort {
    public void reserve(long productId, int qty) {
        (flags.isOn("inventory-remote") ? remote : local)
            .reserve(productId, qty);
    }
}""", "java", "抽象分支（节选）", size=18, type_speed=70), at="抽象分支")
s.focus(jc, [1, 2, 3, 4, 5, 6, 7], at="先抽一个接口")
s.say("再用一个开关决定走哪边，开关放在配置中心，随时能切。订单代码只认识接口，完全不知道背后换了人。")
s.focus(jc, [9, 10, 11, 12, 13, 14, 15], at="开关")
s.add(C(1050, 220, 400, 90, "开关", "Nacos 配置 · Unleash · FF4j", "🎚️", AMBER, size=22), at="开关放在配置中心")
s.say("迁复杂规则时，再加两招：并行运行，新旧都算一遍，比对结果；防腐层，把老系统的脏模型翻译成新模型。")
s.add(C(1050, 350, 400, 90, "并行运行", "新旧都算，以老为准，记录差异", "⚖️", PURPLE, size=22), at="并行运行")
s.add(C(1050, 480, 400, 90, "防腐层", "老模型只出现在一个翻译类里", "🛡️", TEAL, size=22), at="防腐层")

# ---------------------------------------------------------------- 8. 拆数据库
s = v.scene("数据库怎么拆", "最难的那一步，分五步走")
s.say("代码好拆，数据难拆。第一步，在单体里就把表的归属划清，消灭跨模块的 JOIN。这一步最重要。")
steps = [("① 划清归属", "消灭跨模块 JOIN", "🧹", TEAL, "表的归属"),
         ("② CDC 同步", "Debezium + Kafka", "🔁", PURPLE, "变更日志"),
         ("③ 切读", "对账确认一致", "📖", BLUE, "切读"),
         ("④ 切写", "带开关，能切回", "✍️", ORANGE, "切写"),
         ("⑤ 删老表", "确认没人再用", "🗑️", GREEN, "删掉老表")]
sn = []


def step(i):
    t, sub, ic, col, at = steps[i]
    el = s.add(N(150 + i * 245, 280, t, ic, col, w=215, h=150, sub=sub, size=22), at=at)
    if sn:
        s.add(Arrow(sn[-1], el, color=col), at=at)
    sn.append(el)


step(0)
s.add(Pulse(sn[0], color=AMBER, duration=2.5), at="这一步最重要")
s.say("然后新服务建自己的库，用 Debezium 监听老库的变更日志，同步过来。再切读、切写，最后删掉老表。")
for i in range(1, 5):
    step(i)
s.say("图省事让代码双写两个库？两次写不在一个事务里，一定要配对账任务。")
s.add(Bubble(640, 520, "双写 = 必须配对账", w=360, color=RED, icon="⚠️", tail=None), at="双写")

# ---------------------------------------------------------------- 9. 反向演进
s = v.scene("反向演进", "拆多了，就合回来")
s.say("演进不是单行道。一个需求要改五个服务还得一起发布，服务比人还多，到处是分布式事务，这些都说明拆多了。")
small = []
for i, (t, at) in enumerate([("订单服务", "一个需求"), ("购物车服务", "五个服务"), ("结算服务", "一起发布")]):
    small.append(s.add(C(250, 210 + i * 110, 300, 80, t, icon="📦", color=ORANGE, size=22), at=at))
s.add(C(1000, 230, 400, 80, "服务数 > 开发人数", icon="👥", color=RED, size=22), at="服务比人还多")
s.add(C(1000, 340, 400, 80, "到处是分布式事务", icon="🔗", color=RED, size=22), at="分布式事务")
s.say("这时把它们合并成一个交易服务，内部用模块化单体组织，完全合理。架构为当前的问题服务，问题变了，架构就跟着变。")
for el in small:
    s.hide(el, at="合并成")
s.add(N(250, 320, "交易服务", "🧩", GREEN, w=300, h=170, sub="内部是模块化单体", size=26), at="合并成")
s.add(C(1000, 480, 400, 90, "合并方法和拆分对称", "网关切路由 · 迁数据 · 下线旧服务", "↩️", GREEN, size=22),
      at="完全合理")

# ---------------------------------------------------------------- 10. 决策树
s = v.scene("什么时候往前走一级", "照着问四个问题")
s.say("最后把判断收成一棵树。能说出带数字的痛吗？说不出，就原地不动。痛的根源是多个团队挤在一起吗？不是，就在单体里解决。"
      "模块边界清楚吗？不清楚，先做模块化单体。地基有了吗？没有，先补地基。都满足了，才用绞杀者模式拆一个。")
s.tree({
    "q1": (330, 150, "能说出带数字的痛？", "q"),
    "x1": (165, 255, "原地不动", "x"),
    "q2": (520, 255, "根源是多团队挤一起？", "q"),
    "x2": (360, 360, "单体里解决", "x"),
    "q3": (710, 360, "模块边界清楚？", "q"),
    "x3": (550, 465, "先做模块化单体", "x"),
    "q4": (900, 465, "地基有了？", "q"),
    "x4": (740, 570, "先补地基", "x"),
    "a1": (1090, 570, "绞杀者拆一个", "a"),
}, [("q1", "x1", "说不出"), ("q1", "q2", "能"), ("q2", "x2", "不是"), ("q2", "q3", "是"), ("q3", "x3", "不清"),
    ("q3", "q4", "清楚"), ("q4", "x4", "没有"), ("q4", "a1", "有了")],
    ats=["带数字的痛", "原地不动", "多个团队", "单体里解决", "模块边界清楚", "先做模块化单体", "地基有了", "先补地基",
         "绞杀者模式"], w=230, h=54, size=19)
s.add(Pulse((1090, 570, 115, 27), color=GREEN, duration=2.5), at="拆一个")

# ---------------------------------------------------------------- 11. 工具
s = v.scene("工具点名", "每一步都有现成的工具")
s.say("守边界用 Spring Modulith 和 ArchUnit。切流量用 Spring Cloud Gateway，权重和开关放 Nacos。")
tools = [("Spring Modulith / ArchUnit", "守护模块边界", "🧱", TEAL, "Spring Modulith"),
         ("Spring Cloud Gateway", "绞杀者的接待台", "🚪", BLUE, "Spring Cloud Gateway"),
         ("Nacos", "注册中心 + 配置中心", "🧭", AMBER, "Nacos"),
         ("OpenFeign / gRPC", "服务间调用", "📞", PURPLE, "OpenFeign"),
         ("Debezium + Kafka", "拆库时的数据同步", "🔁", PINK, "Debezium"),
         ("OpenTelemetry / SkyWalking", "链路追踪", "🔍", GREEN, "链路追踪")]
for i, (t, sub, ic, col, at) in enumerate(tools[:3]):
    s.add(C(330, 210 + i * 125, 500, 100, t, sub, ic, col, size=22), at=at)
s.say("服务间调用用 OpenFeign 或者 gRPC，数据同步用 Debezium 加 Kafka，拆第一个服务之前，链路追踪必须先上。")
for i, (t, sub, ic, col, at) in enumerate(tools[3:]):
    s.add(C(950, 210 + i * 125, 500, 100, t, sub, ic, col, size=22), at=at)

# ---------------------------------------------------------------- 12. 总结
s = v.scene("一句话总结")
s.say("先有痛，再有地基，一次只动一块。")
s.add(C(640, 230, 820, 110, "先有痛 · 再有地基 · 一次只动一块", "拆错了，就合回来", "🌱", GREEN, size=28),
      at="先有痛")
s.say("从模块化单体开始，用信号说话，不跟风。决定拆了，就用绞杀者模式和开关，让系统一直在线，每一步都能回退。")
s.bullets(330, 380, [("🧱", "默认：模块化单体"), ("📊", "用带数字的信号说话"), ("🌿", "绞杀者 + 开关，步步可回退")],
          ats=["模块化单体", "用信号说话", "绞杀者模式"], size=24, max_w=640, gap=56)

if __name__ == "__main__":
    v.main("../ch02-10-evolution.mp4")
