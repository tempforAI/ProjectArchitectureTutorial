"""
第 5 章第 4 节视频：分布式事务

预览：python ch05_04_distributed_transactions.py --preview /tmp/p.png
生成：python ch05_04_distributed_transactions.py ../ch05-04-distributed-transactions.mp4
"""
from explainer import *

v = Video("第 5 章 · 分布式系统的核心问题", "5.4 分布式事务", accent=PURPLE, accent2=AMBER)

# ---------------------------------------------------------------- 1. 片头
v.cover("分布式事务", "要么都成功，要么都撤销",
        "单体里一个事务注解就能搞定的下单，拆成微服务以后，订单、库存、账户各有各的数据库。这一节讲清楚，两阶段提交、T C C、Saga、本地消息表，到底该怎么选。",
        ["🧾", "📦", "💳", "🔁"])

# ---------------------------------------------------------------- 2. 问题
s = v.scene("拆服务以后，事务管不住了", "问题")
s.say("单体的时候，下单要创建订单、扣库存、扣余额，四张表在同一个数据库，一个事务包住，出错全部回滚。")
mono = s.add(Panel(330, 370, 520, 380, "单体：一个数据库，一个事务", GREEN), at=0.0)
for i, (t, ic) in enumerate([("订单表", "🧾"), ("库存表", "📦"), ("账户表", "💳")]):
    s.add(Card(330, 270 + i * 95, 360, 70, t, icon=ic, color=GREEN, size=22), at=["创建订单", "扣库存", "扣余额"][i])
s.add(Mark(330, 590, ok=True, size=44), at="全部回滚")
s.say("拆成微服务以后，每个服务有自己的数据库。订单服务的事务，只管得住订单库。")
svcs = [(800, 240, "订单服务", "🧾", PURPLE), (800, 380, "库存服务", "📦", TEAL), (800, 520, "账户服务", "💳", BLUE)]
for x, y, t, ic, col in svcs:
    s.add(Card(x, y, 240, 80, t, icon=ic, color=col, size=22), at="拆成微服务")
    s.add(Emoji(1000, y, "🗄️", 44), at="自己的数据库")
s.add(Pulse((800, 240, 125, 45), PURPLE, duration=3), at="只管得住")
s.say("库存扣了，钱也扣了，最后一步超时，订单回滚了。可库存和账户早就在自己的库里提交了，回滚不了。")
s.add(Text(1140, 380, "已提交", 22, RED, bold=True), at="库存扣了")
s.add(Text(1140, 520, "已提交", 22, RED, bold=True), at="钱也扣了")
s.add(Text(1140, 240, "回滚了", 22, AMBER, bold=True), at="订单回滚了")
s.add(Bubble(800, 140, "库存少了，钱没了，订单却没有", w=380, color=RED), at="回滚不了")

# ---------------------------------------------------------------- 3. 双写
s = v.scene("更常见的版本：写库 + 发消息", "双写问题")
s.say("就算只有一个数据库，只要你同时写数据库和发消息，也是分布式事务。")
app = s.add(Node(640, 200, "订单服务", "🧑‍🍳", PURPLE, w=200, h=120, size=22), at=0.0)
db = s.add(Node(330, 420, "MySQL", "🐬", TEAL, w=180, h=120, size=22), at="写数据库")
mq = s.add(Node(950, 420, "Kafka", "📨", AMBER, w=180, h=120, size=22), at="发消息")
s.add(Arrow(app, db, TEAL, "① 提交订单"), at="写数据库")
s.add(Arrow(app, mq, AMBER, "② 发消息"), at="发消息")
s.say("先提交订单再发消息，发消息时 Kafka 抖了一下，消息丢了，积分永远不会加。反过来先发消息，数据库又可能提交失败。")
s.add(Mark(950, 300, ok=False, size=48), at="抖了一下")
s.add(Card(950, 570, 360, 64, "积分永远不会加", icon="❌", color=RED, size=21), at="积分永远")
s.add(Card(330, 570, 380, 64, "下游收到不存在的订单", icon="❌", color=RED, size=21), at="反过来")
s.say("两个系统，没法放进一个事务。这和缓存一致性那一节，是同一个病根。")
s.add(Text(640, 340, "两个系统 ≠ 一个事务", 28, AMBER, bold=True), at="同一个病根")

# ---------------------------------------------------------------- 4. 比喻
s = v.scene("连锁店办一场婚宴", "生活比喻")
s.say("打个比方，你的餐厅接了一场婚宴，要同时订宴会厅、订鲜花、订蛋糕，三家店三本账。客户要求三样要么都订上，要么都别订。")
s.add(Emoji(640, 190, "💒", 80, float_amp=4), at="婚宴")
s.say("办法有四种：策划人先问都能接吗，都说能再一起确认；各家先预留，再确认或取消；直接下单，出事了倒着挨个撤；自己先记账，店员慢慢打电话通知。")
cards = [(330, 330, "策划人统一确认", "两阶段提交", "🧑‍💼", BLUE, "策划人"),
         (950, 330, "先预留，再确认或取消", "T C C", "🔒", PURPLE, "预留"),
         (330, 490, "直接做，出事倒着撤", "Saga", "↩️", AMBER, "倒着"),
         (950, 490, "先记账，慢慢通知", "本地消息表", "📒", GREEN, "记账")]
for x, y, t, sub, ic, col, at in cards:
    s.add(Card(x, y, 520, 120, t, sub, ic, col, size=23, sub_size=19), at=at)

# ---------------------------------------------------------------- 5. 2PC
s = v.scene("两阶段提交：策划人统一指挥", "2PC / XA")
s.say("两阶段提交有一个协调者。第一阶段，它问每个数据库能提交吗？数据库把事做完但不提交，锁住这些行，投赞成票。")
co = s.add(Node(640, 190, "协调者", "🧑‍💼", BLUE, w=190, h=110, size=22), at="协调者")
p1 = s.add(Node(330, 450, "订单库", "🗄️", TEAL, w=180, h=110, size=22), at="每个数据库")
p2 = s.add(Node(950, 450, "库存库", "🗄️", TEAL, w=180, h=110, size=22), at="每个数据库")
s.add(Arrow(co, p1, BLUE, "能提交吗", curve=-0.15), at="能提交吗")
s.add(Arrow(co, p2, BLUE, "能提交吗", curve=0.15), at="能提交吗")
s.add(Emoji(330, 565, "🔒", 40), at="锁住")
s.add(Emoji(950, 565, "🔒", 40), at="锁住")
s.say("第二阶段，都赞成就一起提交，有一个反对就一起回滚。问题是，从第一阶段起行就锁着，并发一高全在排队。")
s.add(Text(640, 525, "全部赞成 → 提交｜有人反对 → 回滚", 24, GREEN, bold=True), at="一起提交")
s.say("更要命的是，协调者在两个阶段之间挂了，数据库既不敢提交也不敢回滚，只能干等。所以互联网高并发的主链路，基本不用它。")
s.add(Mark(780, 140, ok=False, size=50), at="挂了")
s.add(Bubble(640, 595, "锁一直不放，只能干等", w=320, color=RED, tail=None), at="干等")

# ---------------------------------------------------------------- 6. TCC
s = v.scene("TCC：把预留做进业务", "Try · Confirm · Cancel")
s.say("T C C 把预留交给业务自己做。Try 检查并冻结资源，比如把一百块从可用余额挪到冻结金额。")
s.add(Card(250, 260, 330, 100, "Try", "冻结 100：可用 → 冻结", "🧊", BLUE, size=24, sub_size=18), at="Try")
s.say("都成功就 Confirm，扣掉冻结的钱；有一个失败就 Cancel，解冻。Try 完就提交本地事务，不长时间锁行，并发好得多。")
s.add(Card(640, 260, 330, 100, "Confirm", "扣掉冻结的 100", "✅", GREEN, size=24, sub_size=18), at="Confirm")
s.add(Card(1030, 260, 330, 100, "Cancel", "解冻，还回可用", "↩️", AMBER, size=24, sub_size=18), at="Cancel")
s.say("代价是每个操作写三个接口，还要防三个坑：重复调用要幂等；Try 没执行就来了 Cancel，叫空回滚，要正常返回；Cancel 之后迟到的 Try，叫悬挂，要拒绝执行。")
s.add(Card(250, 470, 330, 90, "幂等", "Confirm、Cancel 会重试", "🔁", PURPLE, size=22, sub_size=17), at="幂等")
s.add(Card(640, 470, 330, 90, "空回滚", "没 Try 也要能 Cancel", "🕳️", PURPLE, size=22, sub_size=17), at="空回滚")
s.add(Card(1030, 470, 330, 90, "悬挂", "迟到的 Try 要拒绝", "⏳", PURPLE, size=22, sub_size=17), at="悬挂")
s.add(Text(640, 590, "办法：每个参与方一张事务记录表", 24, AMBER, bold=True), at="拒绝执行")

# ---------------------------------------------------------------- 7. Saga
s = v.scene("Saga：一步一步做，出事倒着撤", "补偿")
s.say("Saga 更朴素：创建订单、扣库存、扣款、建运单，每一步直接提交。")
xs = [180, 490, 800, 1110]
names = [("创建订单", "🧾"), ("扣库存", "📦"), ("扣款", "💳"), ("建运单", "🚚")]
nodes = []
for i, (x, (t, ic)) in enumerate(zip(xs, names)):
    nodes.append(s.add(Card(x, 250, 220, 80, t, icon=ic, color=GREEN, size=22), at=t if i < 3 else "建运单"))
for i in range(3):
    s.add(Arrow(nodes[i], nodes[i + 1], GREEN), at=names[i + 1][0] if i < 2 else "建运单")
s.say("建运单失败了，就倒着执行补偿：退款、回补库存、取消订单。")
s.add(Mark(1110, 160, ok=False, size=46), at="失败了")
comp = [(800, "退款"), (490, "回补库存"), (180, "取消订单")]
for x, t in comp:
    s.add(Card(x, 450, 220, 76, t, icon="↩️", color=AMBER, size=22), at=t)
    s.add(Arrow((x, 295), (x, 405), AMBER, dashed=True), at=t)
s.say("记住两点。补偿不是回滚，扣款和退款是两条流水。还有，失败的那一步也要补偿：超时的时候，钱可能已经扣了。")
s.add(Card(380, 590, 480, 64, "补偿 ≠ 回滚：两条流水都在", icon="🧾", color=PURPLE, size=21), at="补偿不是回滚")
s.add(Card(920, 590, 480, 64, "失败的那步也补：可能已经做了", icon="⚠️", color=RED, size=21), at="失败的那一步")

# ---------------------------------------------------------------- 8. 本地消息表
s = v.scene("本地消息表：互联网最常用", "Outbox")
s.say("回到双写问题。本地消息表的办法是：先别发消息，把要发的消息写进同一个数据库，和订单放在一个本地事务里。")
app = s.add(Node(150, 250, "订单服务", "🧑‍🍳", PURPLE, w=170, h=110, size=21), at="本地消息表")
pnl = s.add(Panel(500, 250, 360, 230, "订单库 · 一个本地事务", TEAL), at="同一个数据库")
s.add(Card(500, 220, 280, 60, "orders：订单", color=TEAL, size=20), at="同一个数据库")
s.add(Card(500, 300, 280, 60, "outbox：待发消息", color=GREEN, size=20), at="写进")
s.add(Arrow(app, (320, 250), PURPLE), at="本地事务")
s.say("后台投递任务每隔半秒扫一遍，发到 Kafka，发成功再标记已投递。Kafka 挂了，下单照样成功，消息等它恢复再补发。")
rl = s.add(Node(860, 250, "投递任务", "🔄", AMBER, w=170, h=110, size=21), at="投递任务")
kf = s.add(Node(1150, 250, "Kafka", "📨", AMBER, w=150, h=110, size=21), at="发到 Kafka")
a1 = s.add(Arrow((680, 300), rl, AMBER, "扫 NEW"), at="扫一遍")
a2 = s.add(Arrow(rl, kf, AMBER, "发送"), at="发到 Kafka")
s.add(Flow(a2, AMBER, count=2, speed=0.5), at="发到 Kafka")
s.add(Card(860, 430, 320, 64, "Kafka 挂了：下单照样成功", icon="🛡️", color=GREEN, size=20), at="下单照样成功")
s.say("投递可能重复，所以消费者按消息编号去重。至少投递一次，加上幂等消费，效果就是恰好一次。用 RocketMQ 的话，它的事务消息把这件事做进了消息队列。")
pt = s.add(Node(1150, 470, "积分服务", "🎁", BLUE, w=150, h=110, size=21), at="消费者")
s.add(Arrow(kf, pt, BLUE, "去重"), at="按消息编号去重")
s.add(Text(500, 450, "至少一次 + 幂等 = 恰好一次", 24, GREEN, bold=True), at="恰好一次")
s.add(Card(500, 560, 420, 64, "RocketMQ 事务消息：半消息 + 回查", icon="📨", color=AMBER, size=20), at="RocketMQ")

# ---------------------------------------------------------------- 9. 代码
s = v.scene("投递任务的关键几行", "outbox.py")
s.say("看一下 Python 版的投递任务。查出所有待投递的消息，逐条发送，并且等 Kafka 确认。")
code = s.add(Code(50, 125, 760, 450, '''
async def relay_once():
    rows = order_db.execute(
        "SELECT event_id, topic, payload FROM outbox "
        "WHERE status = 'NEW' ORDER BY id LIMIT 100").fetchall()
    for row in rows:
        try:
            await producer.send_and_wait(row["topic"],
                                         row["payload"].encode())
        except Exception:
            # 发不出去：留着 NEW，下一轮再试
            continue
        # 发成功才标记。在这之前挂了，下一轮会重发
        order_db.execute(
            "UPDATE outbox SET status = 'SENT' WHERE event_id = ?",
            (row["event_id"],))
''', "python", "Python · 投递任务", size=17, type_speed=90), at=0.0)
s.focus(code, [2, 3, 4], at="待投递")
s.focus(code, [7, 8], at="等 Kafka 确认")
s.say("发不出去就留着，下一轮再试。发成功了才标记已投递。")
s.focus(code, [9, 10, 11], at="下一轮再试")
s.focus(code, [12, 13, 14, 15], at="标记已投递")
s.add(Card(1040, 250, 400, 90, "发不出去：留着 NEW", "Kafka 恢复后自动补发", icon="🔁", color=AMBER, size=22,
           sub_size=17), at="下一轮再试")
s.say("注意，标记之前进程挂了，下一轮会重发一次，所以消费者必须幂等。演示里消息投了两次，积分只加了一次。")
s.add(Card(1040, 380, 400, 90, "标记前挂了：会重发", "消费者按 eventId 去重", icon="⚠️", color=RED, size=22,
           sub_size=17), at="重发一次")
s.add(Bars(870, 510, [("不去重", 200, RED), ("去重", 100, GREEN)], max_value=200, length=170, bar_h=30, gap=44,
           size=19, unit=" 分", label_w=100), at="只加了一次")

# ---------------------------------------------------------------- 10. 对比
s = v.scene("五种方案，一张表看清", "对比")
s.say("放在一起比。两阶段提交强一致，但性能最差。T C C 性能好，代码量翻三倍。Saga 适合长流程和第三方，要写补偿。"
      "本地消息表和事务消息最省事，前提是下游一定能成功。")
s.table(70, 140, [260, 200, 180, 220, 280], ["方案", "一致性", "性能", "改造成本", "适合"], [
    ["2PC / XA", "强一致", "差", "低", "少量库、低并发"],
    ["TCC", "最终一致", "好", "高", "扣库存、扣余额"],
    ["Saga", "最终一致", "好", "中", "长流程、有第三方"],
    ["本地消息表", "最终一致", "好", "低", "下游一定能成功"],
    ["事务消息", "最终一致", "好", "低", "在用 RocketMQ"],
], ats=["两阶段提交强一致", "代码量翻三倍", "长流程", "本地消息表", "事务消息"], row_h=62, size=20,
    highlight_col=None)
s.say("Seata 一个框架就提供了 A T、T C C、Saga、X A 四种模式。")
s.add(Text(640, 560, "Seata：AT · TCC · Saga · XA 四种模式", 26, AMBER, bold=True), at="Seata")

# ---------------------------------------------------------------- 11. 决策树
s = v.scene("怎么选", "决策树")
s.say("怎么选？先问能不能调整服务边界，放进一个库。不能，再问能接受最终一致吗？绝大多数业务能。"
      "然后看下游失败时，要不要撤销上游。不用撤，就用本地消息表。要撤，资源类操作用 T C C，长流程用 Saga。")
s.tree({
    "q0": (640, 150, "能放进一个库吗？", "q"),
    "a0": (330, 250, "本地事务", "a"),
    "q1": (930, 250, "能接受最终一致吗？", "q"),
    "a1": (720, 360, "2PC / XA", "x"),
    "q2": (1080, 360, "要撤销上游吗？", "q"),
    "a2": (760, 470, "本地消息表", "a"),
    "q3": (1080, 470, "资源类、能预留？", "q"),
}, [("q0", "a0", "能"), ("q0", "q1", "不能"), ("q1", "a1", "不能"), ("q1", "q2", "能"),
    ("q2", "a2", "不用"), ("q2", "q3", "要")],
    ats=["调整服务边界", "放进一个库", "最终一致吗", "绝大多数", "撤销上游", "本地消息表", "资源类"],
    w=230, h=60, size=18)
s.add(Arrow((1040, 500), (960, 545), MUTED, "是"), at="资源类")
s.add(Card(930, 570, 180, 50, "TCC", color=GREEN, size=20), at="资源类")
s.add(Arrow((1110, 500), (1140, 545), MUTED, "否"), at="长流程用")
s.add(Card(1150, 570, 180, 50, "Saga", color=GREEN, size=20), at="长流程用")
s.say("不管选哪种，参与方都要幂等，最后再加一层对账兜底。")
s.add(Card(300, 470, 380, 110, "所有方案的地基", "幂等（5.3）+ 对账兜底", "🧱", PURPLE, size=22, sub_size=18),
      at="对账兜底")

# ---------------------------------------------------------------- 12. 总结
s = v.scene("一句话总结", "5.4 小结")
s.say("总结：能不用分布式事务就不用，先想服务边界和最终一致。写库加发消息，用本地消息表或事务消息。"
      "需要撤销上游，资源类用 T C C，长流程用 Saga。两阶段提交留给低并发的强一致场景。所有方案，都靠幂等和对账托底。")
s.bullets(110, 190, [("🧭", "能不用就不用：先想服务边界、最终一致"), ("📒", "写库 + 发消息：本地消息表 / 事务消息"),
                     ("↩️", "要撤销上游：资源类 TCC，长流程 Saga"), ("🧱", "幂等 + 对账，是所有方案的地基")],
          ats=["能不用", "写库加发消息", "需要撤销上游", "所有方案"], size=27, gap=90, max_w=720)
s.add(Emoji(1070, 370, "🤝", 160, float_amp=6), at=0.1)

if __name__ == "__main__":
    v.main("../ch05-04-distributed-transactions.mp4")
