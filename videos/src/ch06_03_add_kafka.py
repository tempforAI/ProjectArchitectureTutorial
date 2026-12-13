"""
第 6 章第 3 节视频：下单慢了，加 Kafka 做异步（约 4 分钟）

预览：python ch06_03_add_kafka.py --preview /tmp/ch6_p.png
生成：python ch06_03_add_kafka.py ../ch06-03-add-kafka.mp4
"""
from __future__ import annotations

from explainer import (AMBER, BLUE, GREEN, MUTED, ORANGE, PINK, PURPLE, RED, TEAL, Arrow, Bars, Bubble, Card,
                       Code, Counter, Emoji, Flow, Mark, Node, Panel, Pulse, Text, Video)

v = Video("第 6 章 · 贯穿实战", "6.3 加 Kafka 做异步", accent=PURPLE, accent2=AMBER)

# ---------------------------------------------------------------- 片头
v.cover("下单慢了：加 Kafka 做异步", "电商下单系统的十年演进 · 第 3 步",
        "第三年，读的问题解决了，写的链路却越来越长、越来越脆。这一节，我们给系统装一套叫号系统。",
        ["🎫", "🧾", "🛵", "📮"])

# ---------------------------------------------------------------- 1. 信号
s = v.scene("第三年发生了什么", "写的链路越来越长")
s.say("日活涨到一百万。支付回调的 P99 涨到两秒半，支付平台等不及就重发，每天三千多次。")
for i, (ic, name, val, col, at) in enumerate([("🐢", "支付回调 P99", "800 ms → 2.5 秒", RED, "两秒半"),
                                              ("🔁", "支付平台重复回调", "每天 3000 多次", ORANGE, "重发"),
                                              ("🔌", "数据库连接池", "晚高峰被占满", AMBER, 0.95)]):
    s.add(Card(330, 200 + i * 100, 520, 84, name, sub=val, icon=ic, color=col, size=24, layout="row"), at=at)
s.say("最惨的一次，物流公司接口故障三十分钟，这三十分钟里所有支付回调都失败了。用户钱付了，订单还显示待支付。")
s.add(Node(900, 260, "物流公司", "🚚", RED, w=170, h=130), at="物流公司")
s.add(Mark(1000, 200, ok=False, size=56), at="故障")
s.add(Counter(900, 400, 0, 30, size=52, color=RED, fmt="{:.0f} 分钟"), at="三十分钟")
s.add(Bubble(950, 520, "钱付了，订单还是待支付", w=380, icon="😡", tail=None, color=RED), at="钱付了")
s.say("问题只有一句话：支付回调里，夹着太多可以晚点做的事。")
s.add(Text(640, 600, "主流程里夹着太多「可以晚点做」的事", 30, AMBER, bold=True), at="问题只有")

# ---------------------------------------------------------------- 2. 比喻
s = v.scene("先打个比方", "装一套叫号系统")
s.say("面馆接了外卖，单子多了好几倍。以前收银员收完钱，要亲自下面、打包、叫骑手，弄完才接待下一位。")
cashier = s.add(Node(170, 260, "收银员", "🧑‍💼", AMBER, w=160, h=130), at="收银员")
chain = [("🍜", "下面"), ("📦", "打包"), ("🛵", "叫骑手")]
old = []
for i, (ic, name) in enumerate(chain):
    old.append(s.add(Card(440 + i * 200, 260, 170, 80, name, icon=ic, color=RED, size=24), at=0.4 + i * 0.12))
old.append(s.add(Bubble(640, 400, "一个环节慢，后面全卡住", w=380, icon="⏳", tail=None, color=RED), at="弄完才"))
s.say("装了叫号系统以后，收银员收完钱打一张小票，马上接待下一位。后厨、打包台、骑手站各拿一联，各干各的。")
for el in old:
    s.hide(el, at=0.0)
box = s.add(Node(520, 260, "出单机", "🎫", PURPLE, w=170, h=130, sub="Kafka"), at="打一张小票")
a0 = s.add(Arrow(cashier, box, color=MUTED, label="小票"), at="打一张小票")
s.add(Flow(a0, icon="🧾", count=2, speed=0.6, size=9), at="马上接待")
for i, (ic, name, at) in enumerate([("🍜", "后厨", "后厨"), ("📦", "打包台", "打包台"), ("🛵", "骑手站", "骑手站")]):
    c = s.add(Card(980, 170 + i * 100, 220, 76, name, icon=ic, color=GREEN, size=24), at=at)
    s.add(Arrow(box, c, color=GREEN), at=at)
s.say("每张小票有单号，同一张小票，后厨不会做两碗。这就是消息队列加幂等消费。")
s.add(Bubble(560, 520, "单号 = eventId，同一张不做两遍", w=460, icon="🔢", tail=None, color=PURPLE), at="单号")

# ---------------------------------------------------------------- 3. 哪些必须马上做
s = v.scene("先分清", "哪些事必须马上做")
s.say("上异步之前，先把回调里的每件事过一遍，只问一个问题：晚几秒做完，用户能不能接受？")
s.add(Text(640, 170, "晚几秒做完，能不能接受？", 32, AMBER, bold=True), at="只问一个问题")
s.say("改订单状态必须马上做，用户等着看支付成功。发出消息也必须马上做，消息没发出去，后面什么都不会发生。")
must = s.add(Panel(330, 400, 520, 330, "必须马上做", RED), at="必须马上做")
s.add(Card(330, 330, 420, 70, "改订单状态", icon="✅", color=RED, size=24, layout="row"), at="改订单状态")
s.add(Card(330, 420, 420, 70, "发出「订单已支付」消息", icon="📮", color=RED, size=22, layout="row"), at="发出消息")
s.say("积分、短信、物流，晚几秒没人在意，全部挪到后台。但扣库存不行，用户必须马上知道有没有货。")
s.add(Panel(950, 400, 520, 330, "可以晚几秒", GREEN), at="积分")
for i, (ic, name, at) in enumerate([("⭐", "加积分", "积分"), ("💬", "发短信", "短信"), ("🚚", "建物流单", "物流")]):
    s.add(Card(950, 320 + i * 80, 400, 64, name, icon=ic, color=GREEN, size=22, layout="row"), at=at)
s.add(Card(330, 510, 420, 70, "扣库存：不能异步", icon="📦", color=ORANGE, size=22, layout="row"), at="扣库存不行")

# ---------------------------------------------------------------- 4. 选项
s = v.scene("有哪些选项", "从线程池到 Kafka")
s.say("挪到后台有很多做法：同步并行、线程池、数据库表当队列、RabbitMQ、Kafka 和 RocketMQ。还是加权打分。")
s.table(90, 150, [270, 150, 150, 150, 150, 200],
        ["方案", "可靠", "解耦", "运维低", "生态", "加权总分"],
        [["同步并行", "2", "1", "5", "1", "41"],
         ["线程池", "1", "2", "5", "1", "40"],
         ["数据库表当队列", "5", "2", "4", "1", "55"],
         ["RabbitMQ", "4", "4", "3", "3", "57"],
         ["Kafka", "4", "5", "3", "5", "65"],
         ["RocketMQ", "5", "5", "3", "3", "64"]],
        ats=["同步并行", "线程池", "数据库表", "RabbitMQ", "Kafka 和", "RocketMQ"], row_h=54, size=22,
        header_color=PURPLE, highlight_col=5)
s.say("线程池进程一重启，任务全丢。Kafka 和 RocketMQ 几乎一样高，选 Kafka，是因为数据仓库和推荐系统也要订阅这份事件。")
s.add(Mark(1110, 286, ok=False, size=40), at="任务全丢")
s.add(Pulse((560, 449, 470, 27), color=GREEN, duration=6), at="选 Kafka")
s.add(Mark(1110, 449, ok=True, size=44), at="选 Kafka")
s.add(Bubble(640, 590, "差距远小于用不用消息队列", w=420, icon="⚖️", tail=None, color=AMBER), at="几乎一样高")

# ---------------------------------------------------------------- 5. 设计
s = v.scene("设计", "一个主题，三个消费组")
s.say("设计是这样的：支付回调只做三件事，一个很短的事务改状态，热销榜加一，发一条订单已支付的消息，然后马上返回。")
pp = s.add(Node(130, 330, "支付平台", "🏦", PINK, w=150, h=120), at="支付回调")
pay = s.add(Card(400, 330, 260, 150, "支付模块", sub="改状态 · 榜单 +1 · 发消息", icon="💳", color=AMBER, size=24),
            at="三件事")
a1 = s.add(Arrow(pp, pay, color=PINK), at="支付回调")
s.add(Flow(a1, count=2, speed=0.6, color=PINK), at="马上返回")
k = s.add(Node(720, 330, "Kafka", "📮", PURPLE, w=160, h=130, sub="order-paid · 3 分区"), at="订单已支付")
s.add(Arrow(pay, k, color=PURPLE, label="订单已支付"), at="订单已支付")
s.say("Kafka 里有三个消费组：积分、短信、物流。不同的消费组各自收到全部消息，物流挂了，积分和短信照常。")
groups = [("⭐", "points", GREEN), ("💬", "sms", BLUE), ("🚚", "logistics", ORANGE)]
for i, (ic, name, col) in enumerate(groups):
    c = s.add(Card(1080, 200 + i * 130, 240, 90, name, sub="消费组", icon=ic, color=col, size=24), at=0.15 + i * 0.1)
    ar = s.add(Arrow(k, c, color=col), at=0.15 + i * 0.1)
    s.add(Flow(ar, icon="🧾", count=1, speed=0.5, size=8), at=0.4)
s.add(Mark(1200, 430, ok=False, size=40), at="物流挂了")
s.say("将来要发优惠券，再加一个消费组就行，支付回调一行都不用改。")
s.add(Bubble(560, 560, "加下游 = 加一个消费组", w=380, icon="➕", tail=None, color=GREEN), at="再加一个消费组")

# ---------------------------------------------------------------- 6. 幂等
s = v.scene("关键设计", "同一件事只做一次")
s.say("Kafka 只保证至少投递一次，同一个事件可能来第二次。所以 eventId 不能随机生成，要用订单号拼出来。")
s.add(Card(640, 170, 760, 70, "eventId = \"ORDER_PAID:\" + 订单号", icon="🔢", color=PURPLE, size=24, layout="row"),
      at="订单号拼出来")
code = s.add(Code(60, 230, 720, 300, """def run_once(consumer, event_id, write, external=None):
    if already_done(consumer, event_id):     # 1. 做过了吗？
        return False
    result = external() if external else None  # 2. 外部调用，在事务外
    try:
        with engine.begin() as conn:           # 3. 短事务
            insert_consumed(conn, consumer, event_id)
            write(conn, result)
    except IntegrityError:                     # 主键冲突：刚被做过
        return False
    return True""", "python", "consumers.py（简化）", size=17, type_speed=80), at="至少投递一次")
s.say("每个消费者分三步：先查做过没有；再调外部接口，放在事务外面；最后一个短事务，记下做过了，再写业务数据，主键冲突就跳过。")
s.focus(code, [2, 3], at="先查")
s.focus(code, [4], at="事务外面")
s.focus(code, [6, 7, 8], at="短事务")
s.focus(code, [9, 10], at="主键冲突")
s.add(Card(1050, 330, 380, 90, "consumed_event", sub="主键 (消费者, 事件id)", icon="🗂️", color=TEAL, size=24),
      at="记下做过了")

# ---------------------------------------------------------------- 7. 失败与 offset
s = v.scene("失败了怎么办", "处理完才提交，失败就重试")
s.say("消费者处理成功以后，才提交 offset，也就是读到哪了。先提交再处理，崩一下消息就永远丢了。")
s.add(Card(330, 200, 520, 80, "处理成功 → 再提交 offset", icon="✅", color=GREEN, size=24, layout="row"), at="才提交")
s.add(Card(330, 300, 520, 80, "先提交 → 再处理", sub="崩了就丢", icon="⚠️", color=RED, size=24, layout="row"),
      at="先提交再处理")
s.say("演示一下：把物流接口关掉。支付回调照样八毫秒返回，积分短信照常，物流消费者每秒重试，积压的消息越来越多。")
lg = s.add(Node(900, 230, "物流接口", "🚚", RED, w=170, h=120), at="关掉")
s.add(Mark(990, 170, ok=False, size=50), at="关掉")
s.add(Text(900, 340, "积压 lag", 22, MUTED), at="积压")
s.add(Counter(900, 400, 0, 5, size=54, color=RED, fmt="{:.0f} 条"), at="积压")
s.add(Card(330, 470, 520, 70, "支付回调 8 ms，照常成功", icon="💳", color=GREEN, size=22, layout="row"), at="八毫秒")
s.say("接口恢复以后，积压的消息半秒内补完，运单号自动出现。一次故障，被关在了一个小格子里。")
s.add(Counter(1100, 400, 5, 0, size=54, color=GREEN, fmt="{:.0f} 条"), at="恢复")
s.add(Text(1100, 340, "恢复后", 22, MUTED), at="恢复")
s.add(Bubble(900, 560, "故障被关在一个小格子里", w=380, icon="📦", tail=None, color=GREEN), at="小格子")

# ---------------------------------------------------------------- 8. 效果
s = v.scene("效果：前后对比", "连续 10 笔支付回调")
s.say("实测连续十笔支付回调。同步模式平均八百二十多毫秒，异步模式平均十毫秒左右，机器忙的时候也就几十毫秒。")
s.add(Bars(150, 220, [("同步 sync", 827, RED), ("异步 async", 10, GREEN)], max_value=860, length=700,
           label_w=200, unit=" ms", bar_h=50, gap=90, size=24), at="同步模式")
s.add(Counter(1100, 300, 827, 10, size=60, color=GREEN, fmt="{:.0f} ms"), at="异步模式")
s.say("回调里的事务也缩成了一条 UPDATE，连接池不再被外部调用占满。")
s.add(Card(640, 470, 820, 80, "事务：一条 UPDATE + 两个外部调用 → 只剩一条 UPDATE", icon="🗄️", color=BLUE, size=22,
           layout="row"), at="一条 UPDATE")
s.add(Text(640, 560, "连接池不再被外部调用占满", 26, GREEN, bold=True), at="连接池")

# ---------------------------------------------------------------- 9. 代价
s = v.scene("付出了什么代价", "从「马上」变成「最终」")
s.say("代价是什么？最根本的一条：变成了最终一致。用户刚付完钱，积分页可能还是旧的。")
s.add(Emoji(220, 240, "⏳", 90, float_amp=4), at="最终一致")
s.add(Card(560, 240, 520, 90, "最终一致", sub="积分、短信、运单号晚几秒到", icon="🕒", color=AMBER, size=26), at="最终一致")
s.say("排查变难了，要靠订单号和链路追踪把日志串起来。还要监控积压，处理死信，多运维一个 Kafka 集群。")
for i, (ic, txt, col, at) in enumerate([("🔍", "排查变难：按 orderId 串日志，上链路追踪", BLUE, "排查变难"),
                                        ("📈", "监控积压 lag，处理死信", ORANGE, "监控积压"),
                                        ("🛠️", "多运维一个 Kafka 集群", PURPLE, "多运维")]):
    s.add(Card(640, 380 + i * 66, 820, 56, txt, icon=ic, color=col, size=21, layout="row"), at=at)
s.say("消息也可能没发出去。支付回调可以借支付平台的重试兜底，别的场景要用 Outbox，也就是本地消息表。")
s.add(Bubble(1050, 230, "没人帮你重试时：Outbox", w=340, size=20, icon="📥", tail=None, color=TEAL), at="Outbox")

# ---------------------------------------------------------------- 10. 早晚 + 下一步
s = v.scene("早了会怎样，晚了会怎样", "以及下一步的信号")
s.say("第一天就上 Kafka，三个后端里有一个整天伺候中间件。等出了大事故才上，仓促之间最容易漏掉幂等。")
s.add(Card(330, 200, 500, 110, "太早", sub="一个人整天伺候中间件", icon="🐣", color=AMBER, size=28), at="第一天就上")
s.add(Card(950, 200, 500, 110, "太晚", sub="仓促上线，漏掉幂等", icon="🚒", color=RED, size=28), at="大事故")
s.say("下一步的信号不再是哪个功能慢，而是团队变大了：几十个人改一个仓库，发布老冲突，一个模块出问题拖垮全部。")
for i, (ic, txt, at) in enumerate([("👥", "几十人改一个仓库", "几十个人"), ("💥", "发布老冲突", "发布老冲突"),
                                   ("🧨", "一个模块拖垮全部", "拖垮全部")]):
    s.add(Card(330, 380 + i * 75, 500, 62, txt, icon=ic, color=PURPLE, size=22, layout="row"), at=at)
s.add(Card(950, 455, 440, 110, "下一步：拆分微服务", sub="开分店，各管一块", icon="🏪", color=BLUE, size=26),
      at="团队变大了")

# ---------------------------------------------------------------- 11. 工具 + 总结
s = v.scene("工具点名与总结")
s.say("点名的工具：Kafka，Java 用 Spring Kafka，Python 用 confluent kafka。Debezium 做 Outbox，Prometheus 盯积压，"
      "链路追踪用 OpenTelemetry。决定写进 ADR 零零三。")
tools = [("📮", "Kafka", "3 节点或云托管", PURPLE, "Kafka"),
         ("🌱", "Spring Kafka", "Java 客户端", GREEN, "Spring Kafka"),
         ("🐍", "confluent-kafka", "Python 客户端", BLUE, "Python 用"),
         ("🔄", "Debezium", "Outbox 可靠投递", TEAL, "Debezium"),
         ("📈", "Prometheus", "盯消费积压", AMBER, "Prometheus"),
         ("🧵", "OpenTelemetry", "链路追踪", PINK, "OpenTelemetry")]
for i, (ic, name, sub, col, at) in enumerate(tools):
    s.add(Card(240 + (i % 3) * 400, 180 + (i // 3) * 115, 360, 92, name, sub=sub, icon=ic, color=col, size=22), at=at)
s.say("一句话总结：晚几秒做完也行的事，才挪到后台。消息至少投递一次，所以消费者必须幂等。下一节，我们开分店。")
s.add(Text(640, 450, "能晚点做的才异步，消费者一定幂等", 34, PURPLE, bold=True), at="一句话")
s.add(Card(640, 560, 560, 90, "下一节：6.4 拆分微服务", sub="开分店，各管一块", icon="🏪", color=AMBER, size=26),
      at="下一节")

if __name__ == "__main__":
    v.main("../ch06-03-add-kafka.mp4")
