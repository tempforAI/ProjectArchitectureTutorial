"""
第 6 章第 6 节视频：回顾，每一步为什么在「那个时候」做（约 4 分钟）

预览：python ch06_06_retrospective.py --preview /tmp/ch6_p.png
生成：python ch06_06_retrospective.py ../ch06-06-retrospective.mp4
"""
from __future__ import annotations

from explainer import (AMBER, BLUE, GREEN, MUTED, ORANGE, PINK, PURPLE, RED, TEAL, Arrow, Bars, Bubble, Card,
                       Code, Counter, Flow, Mark, Node, Pulse, Text, Video)

v = Video("第 6 章 · 贯穿实战", "6.6 回顾", accent=TEAL, accent2=AMBER)

# ---------------------------------------------------------------- 片头
v.cover("回顾：每一步为什么在「那个时候」做", "电商下单系统的十年演进 · 收尾",
        "同一个 Redis，第一年上是浪费，第二年上刚好，第三年上就晚了。这一节，我们回头看时机。",
        ["🍜", "📈", "⏰", "🧭"])

# ---------------------------------------------------------------- 1. 面馆的十年
s = v.scene("一家面馆的十年", "把全章的比喻串起来")
s.say("先把比喻串起来。第一年街角小面馆，一个人掌勺。第二年出名了，请个帮手，加个备菜台。")
years = [("🍜", "第 1 年：小面馆", "一个厨房搞定一切", BLUE, "街角小面馆"),
         ("🥬", "第 2 年：备菜台", "请帮手，常用的放手边", GREEN, "备菜台"),
         ("🎫", "第 3 年：叫号系统", "小票分给各个岗位", PURPLE, "叫号系统"),
         ("🏬", "第 5 年：分档口", "各管一块，门口有迎宾", ORANGE, "分成几个档口"),
         ("🚦", "第 7 年：节假日发号", "限流、挂牌、只做招牌菜", RED, "门口发号")]
for i, (ic, name, sub, col, at) in enumerate(years):
    if i == 2:
        s.say("第三年外卖多了，装一套叫号系统。第五年分成几个档口。第七年节假日排长队，门口发号。")
    s.add(Card(640, 150 + i * 88, 700, 72, name, sub=sub, icon=ic, color=col, size=24, layout="row"), at=at)
s.say("老板从来没有第一天就装修成大酒楼。每次改造，都是因为一个能数出来的堵点。")
s.add(Bubble(640, 600, "每一步都被一个「堵点」推着走", w=480, icon="🧱", tail=None, color=AMBER),
      at="能数出来")

# ---------------------------------------------------------------- 2. 时间线
s = v.scene("演进时间线", "箭头上全是数字")
s.say("把五个版本排成一条线，看看箭头上写的是什么。")
xs = [130, 380, 630, 880, 1130]
names = [("v1", "单体", BLUE), ("v2", "+ Redis", GREEN), ("v3", "+ Kafka", PURPLE),
         ("v4", "微服务", ORANGE), ("v5", "保险丝", RED)]
nodes = []
for x, (ver, name, col) in zip(xs, names):
    nodes.append(s.add(Node(x, 260, ver, "", col, w=150, h=96, sub=name), at="五个版本"))
s.say("数据库 CPU 百分之八十五。支付回调两秒半。四十个人一季度回滚六次。大促峰值是容量的四倍。")
labels = [("CPU 85%", "数据库 CPU"), ("回调 2.5 秒", "支付回调"), ("40 人 · 回滚 6 次", "四十个人"),
          ("峰值 = 容量 × 4", "大促峰值")]
for i, (lab, at) in enumerate(labels):
    a = s.add(Arrow(nodes[i], nodes[i + 1], color=AMBER), at=at)
    s.add(Card((xs[i] + xs[i + 1]) / 2, 400 + (i % 2) * 80, 230, 62, lab, color=AMBER, size=20, layout="row"),
          at=at)
    s.add(Flow(a, count=1, speed=0.5, color=AMBER), at=at)
s.say("没有一条是大家觉得该升级了，也没有一条是别的公司都这么做。")
s.add(Text(640, 590, "推动演进的，是看得见的数字", 30, TEAL, bold=True), at="大家觉得")

# ---------------------------------------------------------------- 3. 瓶颈不同
s = v.scene("规律一：每一步的瓶颈不一样", "量的问题，还是人的问题")
s.say("再看每一步堵在哪。Redis 解决重复的读；Kafka 解决慢的下游；微服务解决人太多；保险丝解决峰值。")
s.table(130, 160, [260, 420, 340],
        ["步骤", "堵在哪", "量还是人"],
        [["v2 Redis", "数据库被重复的读压垮", "量"],
         ["v3 Kafka", "主流程被慢的下游拖住", "量 + 稳定性"],
         ["v4 微服务", "太多团队挤一个部署单元", "人"],
         ["v5 保险丝", "峰值远超容量", "瞬时的量"]],
        ats=["重复的读", "慢的下游", "人太多", "解决峰值"], row_h=62, size=23, header_color=TEAL,
        highlight_col=2)
s.say("所以拆微服务不是性能手段。而且顺序不是死的，做票务的公司，保险丝可能比微服务先来。")
s.add(Pulse((640, 377, 520, 30), color=ORANGE, duration=4), at="不是性能手段")
s.add(Bubble(640, 540, "每一步只看自己的信号，不看排第几", w=560, icon="🧭", tail=None, color=GREEN),
      at="顺序不是死的")

# ---------------------------------------------------------------- 4. 提前看
s = v.scene("规律二：信号要提前看", "到线的 70% 就开始准备")
s.say("每份 ADR 最后都写了重新评估的信号。比如数据库 CPU，警戒线是百分之七十。")
s.add(Card(330, 200, 480, 80, "数据库 CPU ≥ 70%", sub="警戒线：该做了", icon="🚨", color=RED, size=26),
      at="警戒线")
s.say("但从决策到上线要好几周，流量不会等你。所以到了百分之五十，还在涨，就该写方案了。")
s.add(Card(330, 310, 480, 80, "到 50% 还在涨", sub="预警线：开始写方案", icon="📝", color=AMBER, size=26),
      at="百分之五十")
s.add(Bars(660, 200, [("第 1 年", 5, GREEN), ("第 2 年初", 50, AMBER), ("第 2 年中", 85, RED)],
           max_value=100, length=300, label_w=140, unit="%", bar_h=44, gap=80, size=22), at="还在涨")
s.say("这也是为什么第一天就要接监控。没有监控，这些数字一个都拿不到，只能凭感觉。")
s.add(Card(640, 520, 620, 80, "第一天：Prometheus + Grafana", sub="看不见信号，就只能凭感觉", icon="📈", color=BLUE,
           size=26), at="接监控")

# ---------------------------------------------------------------- 5. 过早 vs 太晚
s = v.scene("做早了，还是做晚了", "两种失败的形状不一样")
s.say("每一步都有两种失败。做早了，比如十二个 QPS 就上 Redis，八个人拆十五个服务。")
s.add(Card(330, 200, 500, 100, "做早了", sub="12 QPS 上 Redis · 8 人拆 15 个服务", icon="🐢", color=BLUE, size=28),
      at="做早了")
s.say("做晚了，比如物流挂三十分钟，订单全卡住；大促零点，整站挂二十五分钟。")
s.add(Card(950, 200, 500, 100, "做晚了", sub="回调卡 30 分钟 · 整站挂 25 分钟", icon="🔥", color=RED, size=28),
      at="做晚了")
s.say("做早了，代价每天都在付，只有开发知道，能挽回。做晚了，出事那天一次付清，所有人都看见，挽回不了。")
rows = [("每天付一点", "出事那天一次付清", "每天都在付"), ("只有开发知道", "用户和老板都看见", "只有开发知道"),
        ("能删掉、能合回去", "订单和口碑回不来", "能挽回")]
for i, (a, b, at) in enumerate(rows):
    s.add(Card(330, 340 + i * 76, 500, 62, a, color=BLUE, size=22, layout="row"), at=at)
    s.add(Card(950, 340 + i * 76, 500, 62, b, color=RED, size=22, layout="row"), at=at)
s.say("所以架构上不提前，监控和方案要提前。")
s.add(Text(640, 600, "架构不提前，监控和方案要提前", 28, AMBER, bold=True), at="不提前")

# ---------------------------------------------------------------- 6. 没有太早
s = v.scene("有些事没有太早", "第一天就该做的")
s.say("有些事成本很低，第一天就该做：监控、模块边界、条件更新防超卖、外部调用设超时、接口幂等、写 ADR。")
first = [("📈", "监控", "监控"), ("🧱", "模块边界", "模块边界"), ("🛡️", "条件更新防超卖", "条件更新"),
         ("⏱️", "外部调用设超时", "设超时"), ("🔁", "接口幂等", "接口幂等"), ("📝", "写 ADR", "写 ADR")]
for i, (ic, name, at) in enumerate(first):
    s.add(Card(330, 170 + i * 72, 480, 60, name, icon=ic, color=GREEN, size=22, layout="row"), at=at)
s.add(Text(330, 610, "第一天就做", 24, GREEN, bold=True), at="第一天就该做")
s.say("另一些一定要等信号：Redis、Kafka、拆服务、限流阈值、秒杀架构，它们要么贵，要么离不开真实数据。")
later = [("⚡", "Redis", "Redis"), ("📮", "Kafka", "Kafka"), ("🏬", "拆服务", "拆服务"),
         ("🚦", "限流阈值", "限流阈值"), ("🎟️", "秒杀架构", "秒杀架构")]
for i, (ic, name, at) in enumerate(later):
    s.add(Card(950, 170 + i * 72, 480, 60, name, icon=ic, color=AMBER, size=22, layout="row"), at=at)
s.add(Text(950, 610, "等信号再做", 24, AMBER, bold=True), at="一定要等信号")

# ---------------------------------------------------------------- 7. ADR 链
s = v.scene("五份 ADR，一条链", "每一份都指向下一份")
s.say("五份 ADR 不是孤立的。ADR 一写下了三条信号，分别指向了缓存、异步和拆服务。")
a1 = s.add(Node(160, 340, "ADR-001", "📄", BLUE, w=170, h=110, sub="模块化单体"), at="ADR 一")
a2 = s.add(Node(480, 190, "ADR-002", "📄", GREEN, w=170, h=110, sub="Redis"), at="缓存")
a3 = s.add(Node(480, 490, "ADR-003", "📄", PURPLE, w=170, h=110, sub="Kafka"), at="异步")
s.add(Arrow(a1, a2, color=GREEN, label="CPU > 70%"), at="缓存")
s.add(Arrow(a1, a3, color=PURPLE, label="回调 > 1 秒"), at="异步")
s.say("ADR 三里写着团队超过三十人就评估拆分，于是有了 ADR 四。服务一多，大促一来，就有了 ADR 五。")
a4 = s.add(Node(820, 490, "ADR-004", "📄", ORANGE, w=170, h=110, sub="拆服务"), at="ADR 四")
a5 = s.add(Node(1120, 340, "ADR-005", "📄", RED, w=170, h=110, sub="保险丝"), at="ADR 五")
s.add(Arrow(a3, a4, color=ORANGE, label="团队 > 30 人"), at="ADR 四")
s.add(Arrow(a4, a5, color=RED, label="大促"), at="ADR 五")
s.say("ADR 不删只追加。十年后的新人，也能看懂当初为什么这么选。")
s.add(Bubble(820, 200, "ADR 不删，只追加", w=360, icon="🗂️", tail=None, color=TEAL), at="不删只追加")

# ---------------------------------------------------------------- 8. 脚本
s = v.scene("交互式脚本", "输入指标，告诉你在第几步")
s.say("本节的代码，把这些警戒线写成了一个小工具。每一步有三组信号：该做了，临近，和规模太小。")
code = s.add(Code(50, 140, 760, 300, """Step("v4", "6.4 拆成微服务", "微服务", "has_services",
     # 该做了：两条都要有
     all_of(Check("devs", ">=", 30),
            Check("rollbacks", ">=", 3)),
     # 临近：开始准备方案
     any_of(Check("devs", ">=", 20),
            Check("rollbacks", ">=", 3)),
     # 规模太小：做了就是做早了
     all_of(Check("devs", "<", 15)),
     ...)""", "python", "stage_advisor.py（节选）", size=18, type_speed=90), at="小工具")
s.focus(code, [2, 3, 4], at="该做了")
s.focus(code, [5, 6, 7], at="临近")
s.focus(code, [8, 9], at="规模太小")
s.say("拆服务要人多和发布打架两条同时满足。人多但发布不打架，说明模块化单体还管得住。")
s.focus(code, [3, 4], at="两条同时满足")
s.say("跑第五年的数字，它会说：拆微服务该做了，限流熔断临近警戒线。")
s.add(Card(1040, 230, 420, 80, "v4 拆微服务", sub="该做了：40 人 · 回滚 6 次", icon="✅", color=GREEN, size=24),
      at="该做了")
s.add(Card(1040, 350, 420, 80, "v5 限流熔断", sub="临近：峰值 0.5 倍", icon="⏳", color=AMBER, size=24),
      at="临近警戒线")
s.add(Text(640, 560, "Java 和 Python 各一份，单文件、零依赖，输出逐字相同", 24, MUTED), at=0.9)

# ---------------------------------------------------------------- 9. 总结
s = v.scene("一句话总结", "第 6 章到这里结束")
s.say("这十年点名的工具：Redis，Kafka，Spring Cloud Gateway，Nacos，Resilience4j 和 Sentinel，还有贯穿始终的 Prometheus。")
tools = [("⚡", "Redis", GREEN, "Redis"), ("📮", "Kafka", PURPLE, "Kafka"),
         ("🚪", "Spring Cloud Gateway", ORANGE, "Spring Cloud"), ("🧭", "Nacos", TEAL, "Nacos"),
         ("🔌", "Resilience4j / Sentinel", RED, "Resilience4j"), ("📈", "Prometheus", BLUE, "Prometheus")]
for i, (ic, name, col, at) in enumerate(tools):
    s.add(Card(240 + (i % 3) * 400, 190 + (i // 3) * 100, 360, 80, name, icon=ic, color=col, size=22, layout="row"),
          at=at)
s.say("一句话：第一天把边界和监控做好，然后让数字告诉你，下一步什么时候做。")
s.add(Text(640, 450, "第一天做好边界和监控", 32, TEAL, bold=True), at="一句话")
s.add(Text(640, 510, "然后让数字告诉你，下一步什么时候做", 32, AMBER, bold=True), at="让数字")
s.say("拿你自己的项目，跑一遍这个脚本吧。")
s.add(Card(640, 590, 480, 64, "code/06-evolution/retrospective", icon="💻", color=BLUE, size=22, layout="row"),
      at="跑一遍")

if __name__ == "__main__":
    v.main("../ch06-06-retrospective.mp4")
