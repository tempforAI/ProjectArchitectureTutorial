"""
第 2 章第 9 节视频：Serverless，用多少付多少的「共享厨房」（约 4 分钟）

预览：python ch02_09_serverless.py --preview /tmp/p.png
生成：python ch02_09_serverless.py ../ch02-09-serverless.mp4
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


v = Video("第 2 章 · 宏观架构", "2.9 Serverless", accent=AMBER, accent2=TEAL)

# ---------------------------------------------------------------- 片头
v.cover("Serverless", "用多少付多少的「共享厨房」",
        "这一节讲 Serverless，无服务器。服务器当然还在，只是不归你管了。有请求才运行你的代码，按实际用量付钱。",
        ["☁️", "⚡", "🍰", "💰"])

# ---------------------------------------------------------------- 1. 比喻
s = v.scene("先打个比方", "自己租门面，还是用共享厨房")
s.say("你想卖手工蛋糕。第一种，自己租门面，买烤箱雇人。不管今天卖一百个还是一个，房租照付。")
s.add(Panel(330, 340, 520, 400, "自己租门面", RED), at="自己租门面")
s.add(N(330, 250, "门面 + 烤箱", "🏪", RED, w=220, h=130), at="买烤箱")
s.add(C(330, 400, 400, 70, "每月固定房租", icon="💸", color=RED, size=22), at="房租照付")
s.add(C(330, 485, 400, 70, "设备坏了自己修", icon="🔧", color=RED, size=22), at="房租照付")
s.say("第二种，用共享厨房，按小时计费。有订单了去租个灶台，做完就走；没订单的日子，一分钱不花。订单多了，就同时租十个灶台。")
s.add(Panel(950, 340, 520, 400, "共享厨房", GREEN), at="共享厨房")
for i in range(3):
    s.add(Emoji(850 + i * 100, 240, "🍳", 54), at="租个灶台" if i == 0 else "十个灶台")
s.add(C(950, 400, 400, 70, "按用量付费", icon="⏱️", color=GREEN, size=22), at="按小时计费")
s.add(C(950, 485, 400, 70, "没订单不花钱", icon="🆓", color=GREEN, size=22), at="一分钱不花")
s.say("不过共享厨房有规矩：烤箱要预热，东西不能留在灶台上，每次只能用几个小时。这三条，就是 Serverless 的冷启动、无状态和超时。")
s.add(C(640, 600, 900, 60, "烤箱预热 = 冷启动 · 不能留东西 = 无状态 · 限时 = 超时", icon="📜", color=AMBER, size=21),
      at="冷启动")

# ---------------------------------------------------------------- 2. 痛点
s = v.scene("它解决什么问题", "机器大部分时间在空转")
s.say("先看常驻服务器的问题。每天零点的销售日报，一天只跑三十秒，服务器却要开二十四小时。")
s.add(Bars(110, 190, [("服务器开着", 86400, RED), ("日报真正干活", 30, GREEN)], max_value=86400, length=420,
           bar_h=44, gap=80, size=22, unit=" 秒", label_w=200), at="销售日报")
s.say("大促零点流量翻五十倍，自己扩容要买机器、装环境，等机器起来，高峰已经过去了。还有打补丁、换硬盘这些杂事。")
s.add(C(330, 400, 480, 80, "突发流量：扩容来不及", icon="📈", color=AMBER, size=23), at="五十倍")
s.add(C(330, 500, 480, 80, "运维杂事：补丁、监控、宕机", icon="🧰", color=PURPLE, size=23), at="打补丁")
s.say("Serverless 的回答是：不用就不花钱，扩容是平台的事，机器也不用你管。")
for i, (t, ic, col, at) in enumerate([("不用不花钱", "🆓", GREEN, "不用就不花钱"), ("平台自动扩容", "📈", TEAL, "扩容是平台的事"),
                                      ("不用管机器", "☁️", BLUE, "机器也不用你管")]):
    s.add(C(1000, 300 + i * 112, 360, 86, t, icon=ic, color=col, size=24), at=at)

# ---------------------------------------------------------------- 3. 架构
s = v.scene("函数、触发器、实例", "下单链路改成三个函数")
s.say("我们把下单链路改成三个函数。用户的 HTTP 请求经过 API 网关，触发下单函数。下单函数把订单存进托管表，再往队列里丢一条消息。")
u = s.add(Emoji(70, 210, "🧑‍💻", 54), at="用户")
gw = s.add(C(250, 210, 200, 76, "API 网关", icon="🚪", color=BLUE, size=21), at="API 网关")
s.add(Arrow(u, gw, color=BLUE), at="用户")
f1 = s.add(N(530, 210, "createOrder", "⚡", AMBER, w=210, h=145, sub="512 MB · HTTP 触发", size=22), at="下单函数")
a = s.add(Arrow(gw, f1, color=AMBER), at="触发下单函数")
s.add(Flow(a, color=AMBER, count=1, speed=0.7), at="触发下单函数")
tb = s.add(C(530, 420, 280, 76, "托管表", "DynamoDB / 表格存储", "🗄️", TEAL, size=21), at="托管表")
s.add(Arrow(f1, tb, color=TEAL), at="托管表")
q = s.add(C(850, 210, 180, 76, "队列", "SQS / MNS", "📨", PURPLE, size=21), at="队列")
aq = s.add(Arrow(f1, q, color=PURPLE), at="丢一条消息")
s.add(Flow(aq, color=PURPLE, count=2, speed=0.6), at="丢一条消息")
s.say("队列攒够一批消息，触发短信函数。每天零点，定时器触发日报函数。没有请求的时候，一个实例都没有，也不花钱。")
f2 = s.add(N(1120, 210, "sendOrderSms", "⚡", PINK, w=210, h=145, sub="128 MB · 队列触发", size=22), at="短信函数")
s.add(Arrow(q, f2, color=PINK), at="短信函数")
clk = s.add(C(1120, 565, 200, 64, "每天 0 点", icon="⏰", color=GREEN, size=21), at="定时器")
f3 = s.add(N(1120, 415, "dailyReport", "⚡", GREEN, w=210, h=135, sub="256 MB · 定时触发", size=22), at="日报函数")
s.add(Arrow(clk, f3, color=GREEN), at="日报函数")
s.add(Arrow(f3, tb, color=TEAL, dashed=True), at="日报函数")
s.add(Bubble(800, 560, "没请求 = 0 个实例 = 0 元", w=330, color=GREEN, icon="🆓", tail=None), at="也不花钱")

# ---------------------------------------------------------------- 4. Python 代码
s = v.scene("关键代码：一个标准的函数", "Python · AWS Lambda handler")
s.say("看 Python 的下单函数，入口是 handler，参数是 event 和 context。阿里云函数计算的写法也一样。")
code = s.add(Code(60, 130, 760, 470, """# 初始化：只在冷启动时执行一次
time.sleep(0.4)        # 模拟建连接、加载 SDK
orders = cloud.Table("orders", key="orderId")
invocations = 0        # 换个实例就从 0 开始

def handler(event, context):
    global invocations
    invocations += 1
    req = json.loads(event["body"])
    ...
    orders.put(order)                  # 状态放外面
    cloud.queue_send("order-sms", msg) # 慢事丢队列
    return {"statusCode": 201,
            "body": json.dumps(order)}""", "python", "functions/create_order.py", size=18, type_speed=70),
              at="Python")
s.say("关键是分清两块代码。模块顶层的初始化只在冷启动时跑一次，建连接这种耗时的事放这里。")
s.focus(code, [1, 2, 3, 4], at="模块顶层")
s.add(C(1060, 230, 360, 96, "初始化", "冷启动时跑一次", "🔥", ORANGE, size=24), at="模块顶层")
s.say("handler 里的代码每次请求都跑，要尽量快，因为按时间收钱。订单要存到函数外面，慢事丢进队列。")
s.focus(code, [6, 7, 8, 9, 10, 11, 12, 13, 14], at="每次请求")
s.add(C(1060, 380, 360, 96, "handler", "每次请求都跑，越快越省", "⚡", AMBER, size=24), at="每次请求")
s.add(Bubble(1060, 530, "别在 handler 里建连接", w=360, color=RED, icon="⚠️", tail=None), at="存到函数外面")

# ---------------------------------------------------------------- 5. 冷启动
s = v.scene("冷启动和热启动", "烤箱要预热")
s.say("跑一下示例。第一个请求是冷启动，Python 初始化花了四百毫秒，之后的热启动只要二十多毫秒。")
s.add(Bars(110, 180, [("Python 冷启动", 423, ORANGE), ("Python 热启动", 21, GREEN), ("Java+Spring 冷启动", 4160, RED)],
           max_value=4200, length=620, bar_h=40, gap=70, size=21, unit=" ms", label_w=230), at="第一个请求")
s.say("Java 更明显：每个新实例要启动一个 Spring 容器，好几秒。缓解办法有：精简初始化，加大内存，预置并发，"
      "还有 Snap Start 快照和原生镜像。")
s.add(Pulse((540, 320, 300, 26), color=RED, duration=2.0), at="好几秒")
s.bullets(110, 420, [("✂️", "精简初始化，连接放 handler 外面"), ("🧠", "加大内存，CPU 也跟着变大"),
                     ("🔥", "预置并发：提前热好一批实例"), ("📸", "SnapStart 快照 / GraalVM 原生镜像")],
          ats=["精简初始化", "加大内存", "预置并发", "Snap Start"], size=21, max_w=560, gap=48)
s.add(C(1000, 470, 400, 110, "异步任务不怕冷启动", "队列、定时、文件处理，没人在等", "😌", TEAL, size=23),
      at="原生镜像")

# ---------------------------------------------------------------- 6. 并发和缩容
s = v.scene("并发和缩容到 0", "实例随时来，随时走")
s.say("一个实例同一时刻只处理一个请求。突然来六个并发请求，平台就开到六个实例，新开的都要冷启动。")
insts = []
for i in range(6):
    x, y = 240 + (i % 3) * 200, 250 + (i // 3) * 150
    col = GREEN if i == 0 else ORANGE
    el = s.add(N(x, y, f"实例#{i + 1}", "⚡", col, w=150, h=110, sub="热" if i == 0 else "冷启动", size=21),
               at="一个实例" if i == 0 else "六个实例")
    insts.append(el)
six = s.add(Text(440, 525, "6 个并发 = 6 个实例", 26, AMBER, bold=True), at="六个实例")
s.say("二十分钟没有请求，平台把实例全部回收，缩容到零。再来请求，又是冷启动，实例里的变量也从零开始。")
for el in insts + [six]:
    s.hide(el, at="全部回收")
s.add(Text(440, 300, "0 个实例", 40, MUTED, bold=True), at="缩容到零")
s.add(C(1000, 260, 400, 100, "状态不能放内存", "实例回收，变量全没了", "🧊", RED, size=24), at="从零开始")
s.add(C(1000, 400, 400, 100, "函数必须幂等", "平台保证至少一次，可能重复触发", "🔁", PURPLE, size=24), at="从零开始")

# ---------------------------------------------------------------- 7. Java + 队列
s = v.scene("Java 写法和队列触发", "Spring Cloud Function · 部分失败")
s.say("Java 用 Spring Cloud Function，每个函数就是一个普通的 Function。代码里没有任何云厂商的类，换平台只换外面的适配器。")
jc = s.add(Code(60, 130, 700, 300, """@Bean
public Function<Map<String, Object>,
                Map<String, Object>> createOrder() {
    return event -> {
        Map req = json.readValue(event.get("body"));
        Cloud.put("orders", orderId, order);
        Cloud.send("order-sms", msg);
        return response(201, order);
    };
}""", "java", "OrderFunctions.java", size=18, type_speed=70), at="Java")
s.focus(jc, [1, 2, 3], at="普通的 Function")
s.add(C(1030, 220, 400, 90, "没有云厂商的类", "部署时加 adapter 就行", "🔌", BLUE, size=23), at="没有任何云厂商的类")
s.say("队列触发时，一批十条短信有一条手机号不对。别抛异常，那样整批重试，用户会收到两条短信。要返回失败的那一条，只重试它。")
s.add(C(410, 510, 600, 80, "return {batchItemFailures: [第 7 条]}", icon="🎯", color=GREEN, size=22), at="只重试它")
s.add(C(1030, 380, 400, 90, "抛异常 = 整批重试", "已发的用户收到第二条", "❌", RED, size=23), at="整批重试")
s.add(C(1030, 510, 400, 90, "重试几次还失败", "进入死信队列，人工处理", "🪦", PURPLE, size=23), at="只重试它")

# ---------------------------------------------------------------- 8. 计费
s = v.scene("计费：用多少付多少", "流量大了反而更贵")
s.say("计费按请求次数，加上内存乘以执行秒数。拿一个五百一十二兆、每次一百二十毫秒的函数，和两台常驻服务器比一比。")
s.table(80, 150, [280, 300, 300, 240], ["每月请求量", "函数费用", "两台常驻服务器", "谁更省"], [
    ["10 万次", "约 $0", "约 $70", "函数 ✅"],
    ["1000 万次", "约 $5", "约 $70", "函数 ✅"],
    ["1 亿次", "约 $113", "约 $70", "服务器 ✅"],
    ["3 亿次", "约 $353", "约 $70", "服务器 ✅"],
], ats=["五百一十二兆", "一百二十毫秒", "两台常驻服务器", "比一比"], row_h=66, size=22)
s.say("流量小的时候几乎免费，流量大而且平稳的时候，常驻服务器反而更便宜。价格只是示意，以官网为准。")
s.add(C(640, 540, 760, 70, "流量小、忽高忽低 → 函数；大而平稳 → 常驻", icon="⚖️", color=AMBER, size=23),
      at="大而且平稳")

# ---------------------------------------------------------------- 9. 什么时候选
s = v.scene("什么时候用", "核心常驻，边缘交给函数")
s.say("什么时候用？先问，任务几分钟内能跑完吗？跑不完就用常驻服务。再问，需要长连接吗？像弹幕、游戏，别用函数。"
      "最后看流量，小的或者忽高忽低的，用函数；大而平稳的，常驻更省。")
s.tree({
    "q1": (640, 160, "几分钟内能跑完？", "q"),
    "x1": (330, 290, "常驻 / 批处理", "x"),
    "q2": (900, 290, "需要长连接？", "q"),
    "x2": (640, 420, "常驻服务", "x"),
    "q3": (1030, 420, "流量形态？", "q"),
    "x3": (850, 560, "大而平稳：常驻", "x"),
    "a1": (1110, 560, "小或突发：函数", "a"),
}, [("q1", "x1", "否"), ("q1", "q2", "能"), ("q2", "x2", "要"), ("q2", "q3", "不要"), ("q3", "x3", "稳"),
    ("q3", "a1", "突发")],
    ats=["几分钟内能跑完", "常驻服务", "长连接", "别用函数", "最后看流量", "常驻更省", "用函数"],
    w=230, h=58, size=19)
s.add(C(250, 500, 340, 130, "最适合函数", "日报 · 缩略图 · 队列消费 · Webhook", "🎯", GREEN, size=22), at="用函数")

# ---------------------------------------------------------------- 10. 工具
s = v.scene("工具点名", "平台、框架、部署")
s.say("平台方面，AWS Lambda 最成熟，国内常用阿里云函数计算。想在自己的 Kubernetes 集群上缩容到零，用 K native。")
tools = [("AWS Lambda", "最成熟的函数平台", "⚡", AMBER, "AWS Lambda"),
         ("阿里云函数计算", "国内常用，支持预留实例", "☁️", ORANGE, "阿里云函数计算"),
         ("Knative", "Kubernetes 上的 Serverless", "☸️", BLUE, "K native")]
for i, (t, sub, ic, col, at) in enumerate(tools):
    s.add(C(330, 200 + i * 115, 500, 95, t, sub, ic, col, size=23), at=at)
s.say("Java 用 Spring Cloud Function 写可移植的函数，再用 SAM 或者 Serverless Devs 这类工具一键部署。")
s.add(C(950, 230, 440, 95, "Spring Cloud Function", "业务写成 Function，不绑平台", "🍃", GREEN, size=23),
      at="Spring Cloud Function")
s.add(C(950, 360, 440, 95, "AWS SAM / Serverless Devs", "一份配置描述函数和触发器", "📄", PURPLE, size=23),
      at="一键部署")

# ---------------------------------------------------------------- 11. 总结
s = v.scene("一句话总结")
s.say("Serverless 就是共享厨房：不用管厨房，有单才开火，按用量付钱。")
s.add(C(640, 250, 760, 110, "有单才开火，按用量付钱", "服务器还在，只是不归你管", "🍳", AMBER, size=28), at="共享厨房")
s.say("记住它的三条规矩：冷启动、无状态、有时限。核心服务常驻部署，把定时、异步、突发的边缘任务交给函数。")
s.bullets(330, 410, [("🔥", "冷启动：初始化放 handler 外面"), ("🧊", "无状态：数据存到外面"),
                     ("⏱️", "有时限：长任务别用函数")],
          ats=["冷启动", "无状态", "有时限"], size=24, max_w=640, gap=56)

if __name__ == "__main__":
    v.main("../ch02-09-serverless.mp4")
