"""
第 4 章第 11 节视频：工具选型总表（约 4 分钟）

预览：python ch04_11_tool_selection.py --preview /tmp/p.png
生成：python ch04_11_tool_selection.py ../ch04-11-tool-selection.mp4
"""
from explainer import (AMBER, BLUE, GREEN, MUTED, ORANGE, PURPLE, RED, TEAL, Arrow, Bubble, Card, Code, Counter,
                       Emoji, Flow, Mark, Node, Text, Video)

v = Video("第 4 章 · 常用工具", "4.11 工具选型总表", accent=BLUE, accent2=AMBER)

v.cover("工具选型总表", "遇到什么问题 · 先考虑什么工具 · 什么时候别用",
        "这一节把前面讲过的工具放在一起，回答三个问题：遇到问题先考虑哪个工具，每个阶段该引入什么，引入之前要想清楚什么。",
        ["🧰", "🗺️", "🧭", "✅"])

# ---------------------------------------------------------------- 1. 比喻
s = v.scene("先打个比方", "工具箱不是越满越好")
s.say("开一家小面馆，你需要一口好锅、一把好刀、一个冰箱。你不会在开业第一天就买齐中央厨房的全套设备。")
s.add(Node(260, 300, "小面馆", "🍜", GREEN, w=240, h=150, sub="锅 · 刀 · 冰箱"), at="小面馆")
s.add(Node(1020, 300, "中央厨房全套", "🏭", MUTED, w=260, h=150, sub="买来就要养着"), at="中央厨房")
s.add(Mark(1150, 230, ok=False, size=40), at="不会在开业第一天")
s.say("什么时候添设备？遇到具体问题的时候。排队太长，加个备菜台，就是缓存；外卖单太多，设个出单口，就是消息队列。")
s.add(Card(640, 230, 340, 90, "排队太长", "加备菜台 = 缓存", "🥡", ORANGE, size=22), at="排队太长")
s.add(Card(640, 360, 340, 90, "外卖单太多", "设出单口 = 消息队列", "📨", BLUE, size=22), at="外卖单")
s.add(Bubble(640, 540, "先有问题，再选工具", w=360, color=AMBER, tail=None, icon="💡"), at="具体问题")

# ---------------------------------------------------------------- 2. 痛点
s = v.scene("一步到位的代价", "三个人的团队，一半时间在养工具")
s.say("反面例子很常见：创业第一天就上微服务、Kubernetes、Kafka、ELK、链路追踪全家桶。每个工具都要部署、监控、升级，还要有人会修。")
tools = [("K8s", "☸️", BLUE), ("Kafka", "📮", ORANGE), ("ELK", "🔎", AMBER), ("链路", "🧵", TEAL),
         ("微服务", "🧩", PURPLE)]
anchors = ["微服务", "Kubernetes", "Kafka", "ELK", "链路追踪"]
order = [4, 0, 1, 2, 3]
for k, i in enumerate(order):
    n, ic, col = tools[i]
    s.add(Card(170 + k * 235, 230, 200, 100, n, "", ic, col, size=24), at=anchors[k])
s.say("结果三个人的团队，一半时间在维护基础设施，业务迭代慢，错过了窗口期。架构是长出来的，不是一次设计出来的。")
s.add(Counter(640, 420, 0, 50, fmt="维护基础设施 {:.0f}% 时间", size=34, color=RED, duration=1.8), at="一半时间")
s.add(Bubble(640, 540, "架构是长出来的", w=320, color=GREEN, tail=None, icon="🌱"), at="长出来")

# ---------------------------------------------------------------- 3. 原则
s = v.scene("选工具的六条原则", "表格会过时，原则不会")
s.say("第一，先问题后工具，能用数字说清问题。第二，先挖掘已有的，加索引、本地缓存往往就够。第三，托管优先，少自己搭。")
s.bullets(120, 170, [("❓", "先问题，后工具：有数字证明问题存在"),
                     ("🔧", "先挖掘已有的：索引、本地缓存、定时任务"),
                     ("☁️", "托管优先：云上的 Redis、Kafka、K8s")],
          ats=["先问题后工具", "先挖掘已有的", "托管优先"], size=24, max_w=1040, gap=70)
s.say("第四，同类工具不超过两种。第五，两个都行时，选团队熟悉的。第六，想好退路，业务代码隔一层接口。决定之后，写一份架构决策记录。")
s.bullets(120, 380, [("✌️", "每一类不超过两种"),
                     ("👥", "选团队熟悉、公司已经在用的"),
                     ("🚪", "想好退路，写一份 ADR")],
          ats=["不超过两种", "选团队熟悉的", "想好退路"], size=24, max_w=1040, gap=70)

# ---------------------------------------------------------------- 4. 总表
s = v.scene("总表：从症状找工具", "第一列是问题，不是工具名")
s.say("总表的第一列是你能观察到的症状。读压力大先想Redis；一个操作要通知多个下游，先想RabbitMQ或RocketMQ；海量事件要多方消费和回放，用Kafka；搜索慢用Elasticsearch；服务找不到对方用Nacos；不知道系统健不健康，上Prometheus。别用的情况同样重要。")
s.table(40, 125, [380, 300, 520],
        ["遇到什么问题", "先考虑", "什么时候别用"],
        [["读多、数据库压力大", "Redis", "强一致；加索引就能解决"],
         ["要通知多个下游", "RabbitMQ / RocketMQ", "调用方必须马上拿结果"],
         ["海量事件、多方消费", "Kafka", "量小；要复杂路由"],
         ["搜索慢、条件复杂", "Elasticsearch", "当主库用；数据量小"],
         ["服务互相找不到", "Nacos / Consul", "已经在 K8s 上"],
         ["不知道系统健不健康", "Prometheus + Grafana", "几乎都需要"]],
        ats=["读压力大", "通知多个下游", "海量事件", "搜索慢", "找不到对方", "健不健康"], row_h=62, size=20)

# ---------------------------------------------------------------- 5. Python 代码
s = v.scene("选型助手：Python 版", "规则写成数据")
s.say("配套代码是一个命令行选型助手。十七条规则放在一个表格文件里，Java和Python共用。核心逻辑只有几行：只看你回答有的症状。")
py = """def recommend(tools, stage, answers):
    now, later = [], []
    for t, a in zip(tools, answers):
        if a != "y":
            continue
        # 有这个症状，但系统还没到该引入这个工具的阶段：
        # 先用更简单的办法
        (now if t.stage <= stage else later).append(t)

    print(f"=== 现在就值得引入（{len(now)} 项）===")
    for t in now:
        print(f"  [{t.area}] {t.tool}")
        print(f"      慎用：{t.avoid}")"""
c = s.add(Code(40, 125, 860, 460, py, "python", "python/tool_selector.py", size=18, type_speed=120),
          at="核心逻辑")
s.focus(c, [3, 4, 5], at="回答有的症状")
s.say("关键在第八行：工具要求的阶段比你现在高，就放进先缓一缓，提醒你先用更简单的办法。")
s.focus(c, [8], at="第八行")
s.add(Card(1080, 260, 320, 100, "tools.tsv", "17 条规则，两种语言共用", "📄", AMBER, size=22), at="先缓一缓")
s.add(Bubble(1080, 430, "数据和逻辑分开", w=280, color=GREEN, tail=None, icon="🧩"), at="更简单的办法")

# ---------------------------------------------------------------- 6. Java 代码
s = v.scene("选型助手：Java 版", "单文件，java 直接运行")
s.say("Java版是一个单文件，用JDK十七直接运行，不用Maven。逻辑完全一样，输出逐字节相同，测试时用diff对比过。")
java = """for (int i = 0; i < Math.min(tools.size(), answers.size()); i++) {
    if (!answers.get(i).equals("y")) {
        continue;
    }
    Tool t = tools.get(i);
    // 有这个症状，但系统还没到该引入这个工具的阶段：先用更简单的办法
    (t.stage() <= stage ? now : later).add(t);
}

System.out.println("\\n=== 现在就值得引入（" + now.size() + " 项）===");
for (Tool t : now) {
    System.out.println("  [" + t.area() + "] " + t.tool());
    System.out.println("      慎用：" + t.avoid());
}"""
c = s.add(Code(40, 125, 900, 470, java, "java", "java/ToolSelector.java", size=17, type_speed=120), at="Java版")
s.focus(c, [7], at="逻辑完全一样")
s.add(Card(1110, 260, 260, 100, "Tool 是 record", "一行一个工具", "☕", BLUE, size=22), at="单文件")
s.add(Bubble(1110, 430, "两个版本输出相同", w=280, color=GREEN, tail=None, icon="✅"), at="diff")

# ---------------------------------------------------------------- 7. 演示
s = v.scene("跑一次：阶段 2 的电商", "症状存在，不等于马上上工具")
s.say("举个例子。一个拆成几个服务的电商，回答了七个有：读压力大、要分布式锁、订单超时取消、各服务重复写鉴权、改配置要发版、不知道系统健不健康、不知道跨服务慢在哪。")
s.add(Text(640, 160, "python tool_selector.py ask 2 yynnynnnnynynnyny", 22, MUTED), at="举个例子")
s.add(Counter(640, 220, 0, 7, fmt="回答有：{:.0f} 项", size=28, color=BLUE, duration=1.5), at="七个有")
s.say("结果六项现在就值得引入：Redis、延时消息、API网关、Nacos、Prometheus。前两个症状都指向Redis，这正是它性价比高的原因。")
now = [("Redis", "🧠", RED), ("延时消息", "⏰", ORANGE), ("API 网关", "🚪", BLUE), ("Nacos", "⚙️", TEAL),
       ("Prometheus", "📊", ORANGE)]
for i, (n, ic, col) in enumerate(now):
    s.add(Card(170 + i * 235, 330, 200, 90, n, "", ic, col, size=22),
          at=["Redis", "延时消息", "API网关", "Nacos", "Prometheus"][i])
s.add(Bubble(170, 450, "两个症状都指向它", w=260, color=RED, tail="up"), at="性价比")
s.say("跨服务慢在哪，这个问题是真的，但只有几个服务时，日志里带上traceId就能查个大概。链路追踪放进先缓一缓。")
s.add(Card(880, 530, 520, 90, "先缓一缓：链路追踪", "先这样做：日志里带上 traceId", "🧵", MUTED, size=20),
      at="先缓一缓")

# ---------------------------------------------------------------- 8. 决策树
s = v.scene("总决策树", "每条路上都有一个更简单的分叉")
s.say("把规则画成一棵树。接口慢，先问优化过SQL和索引没有，还慢再上Redis。同步链太长，先问量大不大、要不要回放，不需要就用RabbitMQ或RocketMQ。服务找不到对方，先看是不是已经在Kubernetes上。部署难，先问服务多不多、有没有人运维，没有就用Compose。")
s.tree({"q": (640, 160, "遇到了什么症状？", "q"),
        "r": (190, 310, "优化过 SQL 和索引？", "q"),
        "r1": (190, 470, "还慢才上 Redis", "a"),
        "m": (500, 310, "量大、要回放？", "q"),
        "m1": (500, 470, "否：RabbitMQ / RocketMQ", "a"),
        "g": (810, 310, "已经在 K8s 上？", "q"),
        "g1": (810, 470, "否：Nacos + 网关", "a"),
        "d": (1110, 310, "服务多、有人运维？", "q"),
        "d1": (1110, 470, "否：Compose 就够", "a")},
       [("q", "r", "接口慢"), ("r", "r1", ""), ("q", "m", "调用链长"), ("m", "m1", ""),
        ("q", "g", "服务乱"), ("g", "g1", ""), ("q", "d", "部署难"), ("d", "d1", "")],
       ats=["画成一棵树", "接口慢", "还慢", "同步链太长", "不需要就用", "找不到对方", "已经在Kubernetes", "部署难",
            "没有就用"],
       w=270, h=66, size=18)
s.say("每条路上，都有一个先试更简单的办法的分叉。")
s.add(Bubble(640, 590, "能用更简单的办法，就不引入新工具", w=520, color=GREEN, tail=None, icon="🌱"),
      at="更简单的办法")

# ---------------------------------------------------------------- 9. 时间线
s = v.scene("电商的工具演进时间线", "看触发信号，不看日历")
s.say("放到电商的成长过程里。小面馆阶段，单体应用，MySQL、Nginx、Docker，加上基础监控就够了。")
st1 = s.add(Card(220, 300, 340, 200, "阶段 1 小面馆", "MySQL · Nginx · Docker\n基础监控 + 结构化日志", "🍜", GREEN,
                 size=22), at="小面馆")
s.say("拆成几个服务的大餐厅阶段，数据库CPU长期超过六成，加Redis；下单要同步调好几个服务，加消息队列；再加上网关、Nacos和Prometheus。")
st2 = s.add(Card(640, 300, 340, 200, "阶段 2 大餐厅", "Redis · MQ · ES\n网关 · Nacos · Prometheus", "🍽️", BLUE,
                 size=22), at="大餐厅")
a1 = s.add(Arrow(st1, st2, color=MUTED), at="大餐厅")
s.add(Flow(a1, color=BLUE, count=1, speed=0.6), at="大餐厅")
s.add(Bubble(640, 480, "信号：数据库 CPU > 60%", w=320, color=BLUE, tail="up"), at="六成")
s.say("几十个服务的连锁店阶段，大促要扩到平时的五到十倍，再上Kubernetes、Kafka数据管道和链路追踪。")
st3 = s.add(Card(1060, 300, 340, 200, "阶段 3 连锁店", "Kubernetes · Kafka\n链路追踪 · 分库分表", "🏬", PURPLE,
                 size=22), at="连锁店")
a2 = s.add(Arrow(st2, st3, color=MUTED), at="连锁店")
s.add(Flow(a2, color=PURPLE, count=1, speed=0.6), at="连锁店")
s.add(Bubble(1060, 480, "信号：大促扩 5 到 10 倍", w=320, color=PURPLE, tail="up"), at="五到十倍")

# ---------------------------------------------------------------- 10. 检查清单和误区
s = v.scene("引入之前，先过一遍", "检查清单和常见误区")
s.say("引入新工具前，问自己四组问题：能用数字说清问题吗？谁来运维、每月花多少钱？它挂了业务会怎样？一年后要换掉，要改多少代码？")
qs = [("问题", "有数字证明吗？", "❓", BLUE), ("成本", "谁运维？花多少钱？", "💰", AMBER),
      ("可靠性", "挂了怎么降级？", "🛡️", RED), ("退路", "换掉要改多少？", "🚪", TEAL)]
for i, (t, d, ic, col) in enumerate(qs):
    s.add(Card(185 + i * 305, 240, 270, 110, t, d, ic, col, size=24),
          at=["数字", "谁来运维", "挂了", "换掉"][i])
s.say("最常见的误区是简历驱动：理由是新、大厂在用、想学。正确的理由只有一个：它解决了我们的什么问题。")
s.add(Card(380, 470, 440, 100, "简历驱动", "新 · 大厂在用 · 想学", "📄", RED, size=24), at="简历驱动")
s.add(Card(900, 470, 440, 100, "正确的理由", "解决了我们的什么问题", "🎯", GREEN, size=24), at="正确的理由")

# ---------------------------------------------------------------- 11. 总结
s = v.scene("一句话总结", "")
s.say("总结一下。先有问题，再选工具；每条路上先试更简单的办法；按阶段看触发信号逐步引入；引入前过一遍检查清单，写下决策记录。选型助手在仓库里，拿你自己的系统跑一遍试试。")
s.add(Emoji(190, 300, "🧰", 110, float_amp=5), at="先有问题")
s.add(Emoji(190, 470, "🧭", 110, float_amp=5), at="按阶段")
s.bullets(320, 190, [("❓", "先有问题，再选工具"),
                     ("🌱", "每条路上先试更简单的办法"),
                     ("📈", "按阶段看触发信号逐步引入"),
                     ("📝", "过检查清单，写 ADR"),
                     ("💻", "python tool_selector.py")],
          ats=["先有问题", "更简单的办法", "按阶段", "检查清单", "选型助手"], size=24, max_w=860, gap=80)

if __name__ == "__main__":
    v.main("../ch04-11-tool-selection.mp4")
