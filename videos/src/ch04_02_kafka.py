"""
第 4 章第 2 节视频：Kafka，高吞吐的事件流平台（约 4 分钟）

预览：python ch04_02_kafka.py --preview /tmp/kafka_p.png
生成：python ch04_02_kafka.py ../ch04-02-kafka.mp4
"""
from __future__ import annotations

import math

from explainer import (AMBER, BLUE, DIM, FG, GREEN, MUTED, ORANGE, PINK, PURPLE, RED, TEAL, Arrow, Bars, Bubble,
                       Card, Code, Counter, El, Emoji, Flow, Mark, Node, Panel, Pulse, Text, Video, clamp, draw_text,
                       ease, rrect, set_rgba)


class LogRow(El):
    """
    一个分区（一条只追加的日志）：一排格子，格子里是 offset。
    格子会随时间一个个「追加」出来，表示消息不断写进来；bookmark 是消费者的书签位置（可选）。
    """

    def __init__(self, x, y, label, color=BLUE, cells=8, start=2, rate=1.2, cell_w=54, h=44, bookmark=None,
                 bm_color=AMBER):
        super().__init__()
        self.x, self.y, self.label, self.color = x, y, label, color
        self.cells, self.start, self.rate, self.cell_w, self.h = cells, start, rate, cell_w, h
        self.bookmark, self.bm_color = bookmark, bm_color

    def anchor(self):
        w = 120 + self.cells * self.cell_w
        return (self.x + w / 2, self.y, w / 2, self.h / 2)

    def draw(self, cx, a, t):
        al = ease(a)
        draw_text(cx, self.x + 54, self.y, self.label, 20, self.color, al, bold=True)
        n = min(self.cells, self.start + int(t * self.rate))
        for i in range(self.cells):
            x0 = self.x + 112 + i * self.cell_w
            rrect(cx, x0, self.y - self.h / 2, self.cell_w - 6, self.h, 8)
            if i < n:
                k = clamp((t * self.rate - (i - self.start)) * 3) if i >= self.start else 1.0
                set_rgba(cx, self.color, (0.20 + 0.5 * k) * al)
                cx.fill()
                draw_text(cx, x0 + (self.cell_w - 6) / 2, self.y, str(i), 19, FG, al * max(k, 0.3))
            else:
                cx.set_source_rgba(1, 1, 1, 0.05 * al)
                cx.fill()
        if self.bookmark is not None:
            # 书签：随时间往后挪，但永远不超过已经写入的格子
            pos = min(n - 1, self.bookmark + int(t * self.rate * 0.7))
            bx = self.x + 112 + pos * self.cell_w + (self.cell_w - 6) / 2
            by = self.y - self.h / 2 - 8
            cx.move_to(bx, by)
            cx.line_to(bx - 9, by - 14)
            cx.line_to(bx + 9, by - 14)
            cx.close_path()
            set_rgba(cx, self.bm_color, al)
            cx.fill()

    def animating(self, now):
        return now >= self.t_on


v = Video("第 4 章 · 常用工具", "4.2 Kafka", accent=PURPLE, accent2=TEAL)

# ---------------------------------------------------------------- 片头
v.cover("Kafka", "高吞吐的事件流平台",
        "这一节讲Kafka。它是一个高吞吐的事件流平台，几乎所有大公司的日志、埋点、订单事件，都会经过它。",
        ["📒", "🧑‍🍳", "📮", "⚡"])

# ---------------------------------------------------------------- 1. 比喻：流水账本
s = v.scene("先打个比方", "后厨墙上的流水账本")
s.say("饭馆生意大了，服务员点完菜，不再挨个跑去喊厨师、收银和外卖员，而是在后厨墙上的流水账本里写一行，写完就去招呼下一桌。")
waiter = s.add(Node(170, 330, "服务员", "💁", BLUE, w=170, h=150), at="服务员")
book = s.add(Card(560, 330, 300, 330, "", "", "", PURPLE, fill=0.12), at="流水账本")
s.add(Text(560, 195, "流水账本", 24, PURPLE, bold=True), at="流水账本")
lines = ["第 1021 号：3 桌 宫保鸡丁", "第 1022 号：5 桌 酸辣汤", "第 1023 号：外卖 两份饺子", "第 1024 号：3 桌 米饭"]
for i, ln in enumerate(lines):
    s.add(Text(560, 250 + i * 50, ln, 19, FG), at=0.55 + i * 0.1)
a1 = s.add(Arrow(waiter, book, color=BLUE, label="写一行"), at="写一行")
s.add(Flow(a1, color=BLUE, count=2, speed=0.6, icon="📝", size=8), at="写一行")
s.say("炒锅、收银、外卖各自夹着一枚书签，按自己的节奏往下读。账本不会读一行撕一行，新来的统计员也能从第一页开始看。")
stations = [("炒锅", "🍳", 190, ORANGE), ("收银", "💰", 330, GREEN), ("外卖", "🛵", 470, TEAL)]
for name, ic, y, col in stations:
    n = s.add(Card(1010, y, 250, 100, name, "书签：读到第 102x 行", ic, col, size=24), at=name)
    ar = s.add(Arrow(book, n, color=col), at=name)
    s.add(Flow(ar, color=col, count=2, speed=0.5), at=name)
s.add(Bubble(560, 575, "Kafka 就是这本账本", w=300, color=AMBER, icon="💡", tail="up"), at="统计员")

# ---------------------------------------------------------------- 2. 痛点：同步调用一串服务
s = v.scene("没有消息队列时", "下单接口同步调一串服务")
s.say("先看痛点。下单接口里，同步调用积分、短信、仓库、数据分析，用户要等所有下游都做完，一共五百八十毫秒。")
order = s.add(Node(170, 340, "订单服务", "🧾", BLUE, w=180, h=150), at="下单接口")
downs = [("积分", "🎁", 170), ("短信", "📱", 275), ("仓库", "📦", 380), ("数据分析", "📊", 485)]
d_nodes = []
for name, ic, y in downs:
    n = s.add(Card(560, y, 220, 80, name, "", ic, TEAL, size=22), at=name if name != "数据分析" else "数据分析")
    s.add(Arrow(order, n, color=MUTED), at=name if name != "数据分析" else "数据分析")
    d_nodes.append(n)
s.add(Counter(980, 250, 0, 580, "{:.0f} 毫秒", size=52, color=RED, duration=2.0), at="五百八十毫秒")
s.add(Text(980, 320, "用户一直在等", 22, MUTED), at="五百八十毫秒")
s.say("更糟的是，短信服务一挂，下单也跟着失败。每加一个下游，订单服务还得改代码重新发布。")
s.add(Mark(705, 275, ok=False, size=46), at="短信服务一挂")
s.add(Pulse(d_nodes[1], RED, duration=3.0), at="短信服务一挂")
s.add(Bubble(980, 450, "一个不重要的服务，拖垮了最重要的功能", w=330, color=RED, icon="😱"), at="下单也跟着失败")

# ---------------------------------------------------------------- 3. 换成 Kafka
s = v.scene("换成 Kafka 之后", "异步 · 解耦 · 削峰")
s.say("换成Kafka以后，订单服务只写订单、扣库存，再发一条订单已创建的事件，五十毫秒就返回给用户。")
o2 = s.add(Node(150, 340, "订单服务", "🧾", BLUE, w=170, h=140), at="订单服务")
k = s.add(Node(470, 340, "Kafka", "📒", PURPLE, w=180, h=150), at="发一条")
ak = s.add(Arrow(o2, k, color=PURPLE, label="事件"), at="发一条")
s.add(Flow(ak, color=PURPLE, count=3, speed=0.7), at="发一条")
s.add(Counter(150, 470, 580, 50, "{:.0f} 毫秒", size=34, color=GREEN, duration=1.5), at="五十毫秒")
s.say("积分、短信、仓库各自订阅，按自己的速度处理。短信服务挂了，消息就在Kafka里等着；新来一个推荐系统，订单服务一行代码都不用改。")
subs = [("积分", "🎁", 165, TEAL), ("短信", "📱", 270, TEAL), ("仓库", "📦", 375, TEAL), ("推荐系统", "✨", 480, AMBER)]
for name, ic, y, col in subs:
    n = s.add(Card(820, y, 210, 76, name, "", ic, col, size=22), at=name)
    ar = s.add(Arrow(k, n, color=col), at=name)
    s.add(Flow(ar, color=col, count=2, speed=0.45), at=name)
s.say("这就是消息队列的三个价值：异步、解耦、削峰。代价是最终一致，积分可能晚几百毫秒才到账。")
s.bullets(1000, 230, [("⚡", "异步"), ("🔌", "解耦"), ("🌊", "削峰")], ats=["异步", "解耦", "削峰"], size=24,
          max_w=200, gap=70)
s.add(Text(1100, 470, "代价：最终一致", 22, AMBER), at="代价")

# ---------------------------------------------------------------- 4. 核心概念：topic、分区、offset
s = v.scene("核心概念", "topic · 分区 · offset")
s.say("一个topic会被拆成几个分区，每个分区都是一条只往后追加的日志，里面每条消息的序号叫offset。")
rows = []
for i, col in enumerate([BLUE, PURPLE, TEAL]):
    rows.append(s.add(LogRow(560, 220 + i * 95, f"分区 {i}", col, cells=9, start=3 + i, rate=0.9), at="分区"))
s.add(Panel(845, 315, 770, 330, "topic: order-events", PURPLE, dashed=True), at="topic")
s.add(Text(980, 495, "格子里的数字就是 offset", 20, MUTED), at="offset")
s.say("消息写到哪个分区，由key决定。同一个订单号永远进同一个分区，而分区内是严格有序的，所以下单、支付、发货不会乱。")
prod = s.add(Node(200, 315, "生产者", "✍️", BLUE, w=170, h=140), at="key")
s.add(Bubble(200, 470, "key = 订单号", w=190, color=AMBER, icon="🔑", tail="up"), at="同一个订单号")
for i, r in enumerate(rows):
    ar = s.add(Arrow(prod, (570, 220 + i * 95), color=MUTED, curve=0.0), at="同一个订单号")
s.add(Flow(s.beats[-1].adds[-1][0], color=AMBER, count=1, speed=0.5, label="订单 O1"), at="严格有序")
s.add(Text(640, 590, "只有分区内有序，分区之间没有先后", 24, AMBER, bold=True), at="不会乱")

# ---------------------------------------------------------------- 5. 消费者组
s = v.scene("消费者组", "同组分活，不同组各干各的")
s.say("消费者组是最重要的概念。同一个组里，一个分区只分给一个消费者，大家分摊干活；不同的组之间互不影响，每个组都完整收到所有消息。")
ps = []
for i, col in enumerate([BLUE, PURPLE, TEAL]):
    ps.append(s.add(Card(640, 200 + i * 120, 200, 86, f"分区 {i}", "", "📄", col, size=24), at="分区只分给"))
s.add(Panel(230, 320, 330, 300, "积分服务组", GREEN), at="大家分摊")
c1 = s.add(Card(230, 255, 260, 80, "消费者 1", "分区 0、1", "🧑‍💻", GREEN, size=22), at="大家分摊")
c2 = s.add(Card(230, 385, 260, 80, "消费者 2", "分区 2", "🧑‍💻", GREEN, size=22), at="大家分摊")
for p_, c in [(ps[0], c1), (ps[1], c1), (ps[2], c2)]:
    ar = s.add(Arrow(p_, c, color=GREEN), at="大家分摊")
    s.add(Flow(ar, color=GREEN, count=2, speed=0.5), at="大家分摊")
s.add(Panel(1050, 320, 330, 220, "通知服务组", AMBER), at="不同的组")
c3 = s.add(Card(1050, 330, 260, 90, "消费者 1", "三个分区全归它", "🧑‍💻", AMBER, size=22), at="不同的组")
for p_ in ps:
    ar = s.add(Arrow(p_, c3, color=AMBER, dashed=True), at="完整收到")
    s.add(Flow(ar, color=AMBER, count=1, speed=0.35), at="完整收到")
s.say("所以想让更多系统用这份数据，就新建一个组；想处理得更快，就往组里加消费者。但消费者比分区多，多出来的人只能闲着。")
s.add(Bubble(640, 545, "消费者数量 ≤ 分区数，多出来的会闲着", w=480, color=RED, icon="⚠️", tail="up"), at="只能闲着")

# ---------------------------------------------------------------- 6. offset 提交与重复
s = v.scene("消息会不会丢、会不会重复", "关键在什么时候提交 offset")
s.say("消费者处理完一条消息，要告诉Kafka我读到这了，这叫提交offset。先提交再处理，中途崩溃消息就丢了；先处理再提交，崩溃后会重复收到。")
s.table(80, 150, [230, 330, 330, 210], ["策略", "做法", "崩溃时", "叫法"],
        [["先提交", "拿到就提交，再处理", "消息丢了", "至多一次"],
         ["先处理", "处理成功后再提交", "消息重复", "至少一次"],
         ["一起提交", "业务和 offset 同一个事务", "不丢不重", "精确一次"]],
        ats=["先提交再处理", "先处理再提交", "崩溃后会重复"], row_h=62, size=21, highlight_col=None)
s.say("绝大多数业务选至少一次，再加上幂等消费：宁可重复，不能丢，重复的部分由消费者自己认出来跳过。")
s.add(Pulse((640, 306, 550, 34), GREEN, duration=3.5), at="至少一次")
s.add(Card(640, 470, 640, 90, "至少一次 + 幂等消费", "生产环境的标准答案", "✅", GREEN, size=26), at="幂等消费")
s.add(Emoji(1080, 560, "🔁", 56, float_amp=5), at="重复的部分")

# ---------------------------------------------------------------- 7. 幂等消费代码（Java）
s = v.scene("幂等消费", "按 eventId 去重")
JAVA = '''@KafkaListener(topics = "order-events", groupId = "points-service",
               concurrency = "2")
public void onMessage(ConsumerRecord<String, String> rec, Acknowledgment ack) {
    OrderEvent e = json.readValue(rec.value(), OrderEvent.class);
    // ① 处理过了吗？处理过就确认、跳过
    if (processedIds.contains(e.eventId())) {
        ack.acknowledge();
        return;
    }
    // ② 执行业务：加积分
    points.merge(e.userId(), e.amount(), Long::sum);
    // ③ 记下已处理
    processedIds.add(e.eventId());
    // ④ 成功后才提交 offset
    ack.acknowledge();
}'''
s.say("看积分服务的Java代码。每条事件都带一个唯一的eventId。收到消息先查一下，这个事件处理过没有，处理过就直接确认，跳过。")
code = s.add(Code(40, 125, 760, 490, JAVA, "java", "PointsConsumer.java", size=16, type_speed=90), at=0.0)
s.focus(code, [6, 7, 8, 9], at="先查一下")
s.say("没处理过，才加积分，记下已处理，最后提交offset。真实项目里，去重记录要和加积分放进同一个数据库事务。")
s.focus(code, [11, 13, 15], at="才加积分")
s.add(Text(1030, 170, "模拟：处理完还没提交就崩溃", 20, MUTED), at="真实项目")
s.add(Card(1030, 270, 380, 90, "有幂等：300 分", "同一条消息来了两次", "🛡️", GREEN, size=24), at="真实项目")
s.add(Mark(1180, 370, ok=True, size=44), at="去重记录")
s.add(Card(1030, 460, 380, 90, "没幂等：600 分", "支付 300，加了两遍", "💥", RED, size=24), at="同一个数据库事务")
s.add(Mark(1180, 555, ok=False, size=44), at="同一个数据库事务")

# ---------------------------------------------------------------- 8. 重试与死信（Python）
s = v.scene("重试与死信", "一条坏消息不能卡住所有人")
PY = '''for attempt in range(1, MAX_ATTEMPTS + 1):    # 最多试 3 次
    try:
        process(event)
        break
    except PoisonMessageError as e:
        last_error = e
        time.sleep(0.5)                           # 隔 500 毫秒再试
else:
    # 重试用完：转发到死信 topic，带上失败原因
    producer.produce(DLT_TOPIC, key=msg.key(), value=msg.value(),
                     headers={"dlt-exception-message": str(last_error)})
    consumer.commit(message=msg)                  # 提交，继续处理下一条'''
s.say("有些消息怎么处理都会失败，比如数据格式错了。这里用Python演示：最多试三次，每次隔五百毫秒。")
code = s.add(Code(40, 125, 790, 330, PY, "python", "consumers.py", size=16, type_speed=110), at=0.0)
s.focus(code, [1, 2, 3, 7], at="最多试三次")
s.say("三次都失败，就把它转发到死信topic，带上失败原因，然后提交offset，继续处理后面的消息。")
s.focus(code, [10, 11, 12], at="死信")
main = s.add(Card(260, 545, 300, 80, "order-events", "后面的消息照常处理", "📒", PURPLE, size=22), at="转发到死信")
dlt = s.add(Card(1040, 300, 330, 110, "order-events.DLT", "死信：等人工处理", "🪦", RED, size=22), at="死信")
ad = s.add(Arrow((830, 380), dlt, color=RED, label="失败 3 次"), at="失败原因")
s.add(Flow(ad, color=RED, count=1, speed=0.5, icon="☠️", size=8), at="失败原因")
s.add(Bubble(1040, 470, "告警 → 排查 → 修好后重投", w=320, color=AMBER, icon="🚨", tail="up"), at="继续处理")

# ---------------------------------------------------------------- 9. 对比表
s = v.scene("和同类怎么选", "五个常见的消息系统")
s.say("消息队列有五个常见选手。Kafka吞吐最高、能回放；RabbitMQ路由最灵活；RocketMQ原生支持事务消息和延迟消息；Pulsar适合超大规模；Redis Stream最轻量。")
s.table(60, 140, [170, 200, 200, 210, 170, 210],
        ["", "Kafka", "RabbitMQ", "RocketMQ", "Pulsar", "Redis Stream"],
        [["吞吐", "百万级 / 秒", "万级 / 秒", "十万级 / 秒", "百万级 / 秒", "受内存限制"],
         ["回放", "✅", "❌", "✅", "✅", "⚠️"],
         ["灵活路由", "❌", "✅", "⚠️", "⚠️", "❌"],
         ["延迟 / 事务消息", "❌", "⚠️", "✅", "✅", "❌"],
         ["运维难度", "中", "低", "中", "高", "极低"]],
        ats=["Kafka吞吐", "能回放", "路由最灵活", "事务消息", "最轻量"], row_h=62, size=20, highlight_col=1)
s.say("日志、埋点、数据同步和流计算，是Kafka的主场。业务消息要复杂路由，看RabbitMQ；交易类要事务消息，看RocketMQ。下一节细讲。")
s.add(Text(640, 545, "日志 · 埋点 · CDC · 流计算 → Kafka 的主场", 24, PURPLE, bold=True), at="主场")

# ---------------------------------------------------------------- 10. 何时选
s = v.scene("什么时候该用 Kafka", "先问这几个问题")
s.say("最后是怎么选。调用方需要马上拿到结果，就同步调用；消息丢了能接受，进程内异步就够了；"
      "消息不能丢，而且量大、有多个下游或者要回放，才轮到Kafka，否则用数据库任务表或者Redis Stream就够了。")
nodes = {
    "q1": (640, 165, "调用方要马上拿结果？", "q"),
    "a1": (250, 290, "同步调用 HTTP / RPC", "a"),
    "q2": (840, 290, "消息丢了能接受？", "q"),
    "a2": (560, 415, "进程内异步 线程池", "a"),
    "q3": (1030, 415, "量大 / 多下游 / 要回放？", "q"),
    "a3": (790, 545, "数据库任务表 / Redis Stream", "x"),
    "a4": (1130, 545, "Kafka", "a"),
}
edges = [("q1", "a1", "是"), ("q1", "q2", "否"), ("q2", "a2", "能"), ("q2", "q3", "不能"),
         ("q3", "a3", "否"), ("q3", "a4", "是")]
s.tree(nodes, edges, ats=["需要马上", "同步调用", "丢了能接受", "进程内异步", "消息不能丢", "数据库任务表", "才轮到"],
       w=290, h=58, size=19)

# ---------------------------------------------------------------- 11. 工具与总结
s = v.scene("一句话总结", "")
s.say("Kafka身边的常用工具：spring-kafka和confluent-kafka是客户端，Debezium把数据库变更变成消息，Flink做实时计算，Kafka UI用来看积压。")
tools = [("spring-kafka", "Java 客户端", "☕", BLUE), ("confluent-kafka", "Python 客户端", "🐍", GREEN),
         ("Debezium", "数据库变更 → 消息", "🔄", TEAL), ("Flink", "实时计算", "🌊", PURPLE),
         ("Kafka UI", "看积压 Lag", "📈", AMBER)]
for i, (n, sub, ic, col) in enumerate(tools):
    x = 170 + (i % 3) * 470 if i < 3 else 400 + (i - 3) * 480
    y = 210 if i < 3 else 340
    s.add(Card(x, y, 330, 100, n, sub, ic, col, size=22), at=n.split("-")[0] if i < 2 else n)
s.say("一句话：Kafka是一本按key分区、可以回放的流水账本；至少一次投递加幂等消费，是用好它的基本功。代码一条命令就能跑起来。")
s.add(Card(640, 520, 1000, 100, "按 key 分区的流水账本", "至少一次投递 + 幂等消费 + 重试死信", "📒", PURPLE, size=28),
      at="一句话")

if __name__ == "__main__":
    v.main("../ch04-02-kafka.mp4")
