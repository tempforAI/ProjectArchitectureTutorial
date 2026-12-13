"""
第 2 章第 7 节视频：事件驱动架构，用「叫号」代替「站着等」（约 4 分钟）

预览：python ch02_07_event_driven.py --preview /tmp/p.png
生成：python ch02_07_event_driven.py ../ch02-07-event-driven.mp4
"""
from explainer import (AMBER, BLUE, GREEN, MUTED, ORANGE, PINK, PURPLE, RED, TEAL, Arrow, Bars, Bubble, Card,
                       Code, Emoji, Flow, Mark, Panel, Pulse, Rect, Text, Video)


def C(*a, **k):
    """卡片：副标题字号统一放大到 17，保证看得清"""
    k.setdefault("sub_size", 17)
    return Card(*a, **k)


def N(x, y, label, icon="", color=BLUE, w=170, h=150, sub="", size=24):
    """架构图节点（图标在上，名字在下）"""
    return Card(x, y, w, h, label, sub, icon, color, layout="col", size=size, sub_size=16)


v = Video("第 2 章 · 宏观架构", "2.7 事件驱动", accent=AMBER, accent2=PURPLE)

# ---------------------------------------------------------------- 片头
v.cover("事件驱动架构", "用「叫号」代替「站着等」",
        "这一节讲事件驱动架构。服务之间不再打电话等回复，而是像奶茶店叫号一样，做完了就喊一声，谁关心谁去处理。",
        ["🧋", "🔔", "📣", "📨"])

# ---------------------------------------------------------------- 1. 比喻
s = v.scene("先打个比方", "奶茶店的两种取餐方式")
s.say("第一种，站着等。点完单就站在柜台前，盯着店员做完递给你。后面的人只能排在你身后干等。")
s.add(Panel(330, 360, 520, 440, "站着等", RED), at="站着等")
s.add(N(330, 250, "柜台", "🧑‍🍳", RED, w=170, h=130), at="柜台")
for i in range(4):
    s.add(Emoji(180 + i * 100, 440, "🧍", 62), at="排在")
s.add(Text(330, 530, "一个没走，后面全堵着", 22, RED), at="干等")
s.say("第二种，叫号。拿一张小票就可以走开，做好了，叫号屏亮起：A023 请取餐。")
s.add(Panel(940, 360, 600, 440, "叫号", GREEN), at="叫号")
scr = s.add(C(940, 230, 300, 90, "A023 请取餐", icon="🔔", color=AMBER, size=26), at="叫号屏")
s.add(Pulse(scr, color=AMBER, duration=2.5), at="A023")
s.say("妙处在于，一个号亮起，好几拨人都看得到。顾客去取餐，收银台记流水，店长统计销量。明天想加个集点卡，后厨一点都不用改。")
who = [("顾客", "🧑", BLUE), ("收银台", "💰", TEAL), ("店长", "📊", PURPLE)]
for i, (n, ic, col) in enumerate(who):
    c = s.add(N(780 + i * 160, 430, n, ic, col, w=140, h=110, size=21), at=n)
    a = s.add(Arrow(scr, c, color=col, width=2.5), at=n)
    s.add(Flow(a, color=col, count=1, speed=0.6), at=n)
s.add(Bubble(940, 545, "想加集点卡？订阅就行", w=360, color=GREEN, icon="➕", tail=None), at="集点卡")

# ---------------------------------------------------------------- 2. 对应到软件
s = v.scene("对应到软件里", "事件、生产者、主题、订阅者")
s.say("对应到软件里，A023 已做好，就是一个事件，表示已经发生了的事实。后厨是生产者，叫号屏是消息中间件，比如 Kafka。")
rows = [("🔔", "A023 已做好", "事件 OrderCreated：已经发生的事实", AMBER, "一个事件"),
        ("🧑‍🍳", "后厨", "生产者：订单服务", BLUE, "生产者"),
        ("📺", "叫号屏", "消息中间件：Kafka / RabbitMQ", PURPLE, "消息中间件"),
        ("🧑", "顾客、收银台、店长", "订阅者：库存、积分、通知服务", TEAL, "订阅者")]
s.say("顾客、收银台、店长，就是订阅者。它们各自收到事件，各干各的。")
for i, (ic, a, b, col, word) in enumerate(rows):
    y = 170 + i * 70
    beat = 0 if i < 3 else 1
    s.beats[beat].adds.append((C(290, y, 320, 56, a, icon=ic, color=col, size=21), word))
    s.beats[beat].adds.append((Text(485, y, "→", 28, MUTED), word))
    s.beats[beat].adds.append((C(800, y, 600, 56, b, color=col, size=21), word))
s.say("注意，事件用过去时命名，比如订单已创建，而不是发送短信。发事件的人只说发生了什么，不指挥别人干活。")
s.add(C(400, 520, 420, 80, "OrderCreated", "事件：说事实", "✅", GREEN, size=24), at="订单已创建")
s.add(C(880, 520, 420, 80, "SendSms", "命令：指挥别人，耦合还在", "⚠️", RED, size=24), at="发送短信")

# ---------------------------------------------------------------- 3. 痛点
s = v.scene("它解决什么问题", "同步调用链：慢、脆、紧")
s.say("先看不用事件会怎样。下单时，订单服务依次同步调用库存、积分、短信、邮件，耗时一路累加。")
s.add(Bars(90, 180, [("存订单", 20, BLUE), ("扣库存", 50, TEAL), ("加积分", 40, PURPLE), ("发短信", 800, RED),
                     ("发邮件", 300, ORANGE)], max_value=820, length=640, bar_h=36, gap=60, size=21, unit=" ms",
               label_w=140), at="依次")
s.add(Text(1050, 200, "用户要等", 24, MUTED), at="累加")
s.add(Text(1050, 260, "1240 毫秒", 44, RED, bold=True), at="累加")
s.say("这就是第一个痛，慢。第二个痛，脆：短信平台一挂，订单就下不了。")
mk = s.add(Mark(960, 420, ok=False, size=56), at="短信平台一挂")
s.add(Text(1100, 420, "订单失败", 26, RED, bold=True), at="下不了")
s.say("第三个痛，紧：每多一个部门想在下单后做点什么，订单服务都得改代码、重新发布。")
s.add(C(640, 560, 760, 64, "订单服务变成了所有人的瓶颈", icon="🧱", color=AMBER, size=23), at="改代码")

# ---------------------------------------------------------------- 4. 架构
s = v.scene("换成事件驱动", "订单服务只管发，订阅者各干各的")
s.say("换成事件驱动。订单服务只做两件事：存订单，往 Kafka 发一个订单已创建事件，然后马上返回。")
user = s.add(Emoji(80, 340, "🧑‍💻", 60, float_amp=3), at="订单服务")
od = s.add(N(250, 340, "订单服务", "🧾", BLUE, w=170, h=140), at="订单服务")
s.add(Arrow(user, od, color=BLUE), at="订单服务")
kf = s.add(N(560, 340, "Kafka", "📨", PURPLE, w=180, h=150, sub="order-events"), at="Kafka")
ak = s.add(Arrow(od, kf, color=PURPLE, label="OrderCreated"), at="发一个")
s.add(Flow(ak, color=AMBER, count=2, speed=0.7), at="发一个")
s.add(Bubble(250, 200, "约 10 毫秒就返回", w=280, color=GREEN, icon="⚡"), at="马上返回")
s.say("库存、积分、通知三个服务，各自用自己的消费组订阅。每个事件，三个服务都会收到一份。")
subs = [("库存服务", "🏬", TEAL, 190, "库存"), ("积分服务", "⭐", AMBER, 340, "积分"), ("通知服务", "📱", PINK, 490, "通知")]
for n, ic, col, y, word in subs:
    c = s.add(C(950, y, 280, 96, n, "消费组 " + word, ic, col, size=22), at=word)
    a = s.add(Arrow(kf, c, color=col), at=word)
    s.add(Flow(a, color=col, count=2, speed=0.5), at="各自")
s.say("通知服务很慢也没关系，事件在 Kafka 里排着队，它慢慢处理。以后要加统计服务，自己订阅就行，订单服务一行代码都不用改。")
an = s.add(C(560, 545, 220, 70, "统计服务", "新加的", "📊", GREEN, size=20), at="统计服务")
s.add(Arrow(kf, an, color=GREEN, dashed=True), at="自己订阅")

# ---------------------------------------------------------------- 5. 消费组
s = v.scene("最容易搞混的：消费组", "不同组各收一份，同组分摊")
s.say("Kafka 把一个主题分成几个分区，像几条并行的车道。每条消息有一个序号，叫偏移量。")
kp = s.add(Panel(360, 340, 600, 330, "主题 order-events", PURPLE), at="主题")
for p in range(3):
    s.add(Text(120, 240 + p * 100, f"分区 {p}", 20, MUTED, align="left"), at="分区")
    for k in range(6):
        s.add(Rect(210 + k * 70, 215 + p * 100, 56, 50, color=[BLUE, TEAL, AMBER][p], radius=8, grow="none",
                   alpha=0.55), at="车道")
        s.add(Text(238 + k * 70, 240 + p * 100, str(k), 20), at="偏移量")
s.say("不同的消费组，就像不同的部门，每个部门都完整地收到每一条。同一个组里的多台机器，就像一个部门的几个员工，分摊着处理，一条只处理一次。")
s.add(C(940, 220, 440, 90, "不同的组：各收一份", "库存组、积分组、通知组", "📢", GREEN, size=23), at="不同的消费组")
g = s.add(Panel(940, 430, 440, 200, "同一个组：库存服务 × 3 台", TEAL), at="同一个组")
for i in range(3):
    s.add(C(810 + i * 130, 450, 116, 70, f"实例{i + 1}", icon="🖥️", color=TEAL, size=18), at="分摊")
s.say("所以，分区数就是一个组最多能有几台机器同时干活。")
s.add(Text(640, 580, "分区数 = 一个消费组的最大并行度", 26, AMBER, bold=True), at="分区数")

# ---------------------------------------------------------------- 6. Java 代码
s = v.scene("关键代码：发布和订阅", "Java · Spring Kafka")
s.say("看 Java 代码。发布事件只要一行 KafkaTemplate 的 send，用订单号做消息键，保证同一个订单的事件有序。")
code = s.add(Code(60, 130, 760, 460, """// 订单服务：存订单 + 发事件
orders.put(orderId, event);
kafka.send("order-events", event.orderId(),
           json.writeValueAsString(event))
     .get(5, TimeUnit.SECONDS);   // 等 Kafka 确认

// 库存服务：一个注解就是一个订阅者
@KafkaListener(topics = "order-events",
               groupId = "inventory-service")
public void listen(String value) {
    OrderCreated e = json.readValue(value, ...);
    stock.merge(e.productId(), -e.quantity(), Integer::sum);
}""", "java", "OrderController.java / InventorySubscriber.java", size=18, type_speed=70), at="Java")
s.focus(code, [3, 4, 5], at="send")
s.add(C(1040, 230, 380, 90, "key = orderId", "同一订单进同一分区，有序", "🔑", AMBER, size=23), at="消息键")
s.say("订阅只要一个 KafkaListener 注解，关键是 groupId，它决定了这是哪个消费组。")
s.focus(code, [8, 9], at="groupId")
s.add(C(1040, 380, 380, 90, "groupId", "决定「我是哪个部门」", "👥", TEAL, size=23), at="groupId")
s.say("注意订单服务的代码里，完全没有出现库存、积分、通知这些字。它不知道谁在听，也不在乎。")
s.add(C(1040, 530, 380, 80, "发布方不认识订阅方", icon="🙈", color=GREEN, size=22), at="不在乎")

# ---------------------------------------------------------------- 7. Python 去重
s = v.scene("新麻烦：同一条消息来两次", "Python · 订阅者去重")
s.say("事件驱动也有新麻烦。Kafka 默认保证至少投递一次，消费者重启时，同一条事件可能再来一遍。")
pc = s.add(Code(60, 130, 680, 330, """async def on_message(self, value: bytes):
    e = json.loads(value)
    if e["eventId"] in self.seen:   # 处理过了
        self.duplicates += 1
        return                      # 跳过
    self.seen.add(e["eventId"])
    await self.apply(e)             # 真正干活
    self.processed += 1""", "python", "event-driven/python/app/main.py", size=18, type_speed=70), at="至少投递一次")
s.say("所以每个订阅者都要幂等：按事件编号去重，同一个事件处理两次，效果和一次一样。")
s.focus(pc, [3, 4, 5], at="去重")
s.add(C(1010, 200, 440, 80, "演示：重复投递 1 次", "库存没有被重复扣", "🔁", GREEN, size=22), at="效果和一次一样")
s.say("另一个大麻烦叫双写：存了订单，还没发出事件服务就崩了。解决办法是 Outbox，把事件和订单写进同一个数据库事务，再由后台可靠地发出去。")
ob = s.add(Panel(1010, 420, 440, 210, "Outbox 本地消息表", AMBER), at="Outbox")
s.add(C(900, 420, 180, 70, "订单表", icon="🧾", color=BLUE, size=20), at="同一个数据库事务")
s.add(C(1120, 420, 180, 70, "outbox 表", icon="📤", color=AMBER, size=20), at="同一个数据库事务")
s.add(Text(1010, 500, "同一个事务，要么都在要么都不在", 19, MUTED), at="同一个数据库事务")
s.bullets(90, 520, [("🔢", "顺序：同一订单用同一个消息键"), ("🪦", "失败：重试几次后进死信队列")],
          ats=["Outbox", "后台"], size=21, max_w=560, gap=46)

# ---------------------------------------------------------------- 8. 演示结果
s = v.scene("跑一跑看效果", "demo 实测")
s.say("我们跑一下示例代码。通知服务每条短信要一秒，可是五次下单，每次只要十毫秒左右。")
s.add(Bars(110, 200, [("同步调用", 1240, RED), ("发事件", 10, GREEN)], max_value=1300, length=620, bar_h=48,
           gap=90, size=24, unit=" ms", label_w=180), at="五次下单")
s.say("把积分服务暂停，相当于它下线了，期间又下了三单。恢复以后，三单的积分一条不少地补上了。")
s.add(C(330, 450, 460, 110, "积分服务离线期间", "下单照常成功", "⏸️", AMBER, size=24), at="暂停")
s.add(Arrow((570, 450), (700, 450), color=GREEN), at="恢复以后")
s.add(C(940, 450, 460, 110, "恢复后自动补上", "已处理 6 → 9 条", "▶️", GREEN, size=24), at="补上")
s.say("最后新加一个统计服务，它从 Kafka 里把历史订单从头读一遍，一上线就有完整数据。")
s.add(Bubble(640, 580, "新服务补读全部历史：Kafka 读过也不删", w=520, color=PURPLE, icon="📼", tail=None),
      at="从头读一遍")

# ---------------------------------------------------------------- 9. 工具对比
s = v.scene("工具怎么选", "Kafka、RabbitMQ、RocketMQ")
s.say("消息中间件怎么选？Kafka 是一本流水账，读过不删，能回放，吞吐最高。RabbitMQ 像邮局，信取走就没了，但路由很灵活。")
s.table(80, 140, [220, 300, 300, 300], ["", "Kafka", "RabbitMQ", "RocketMQ"], [
    ["本质", "可回放的日志", "读完就删的队列", "面向交易的队列"],
    ["吞吐", "极高", "中等", "高"],
    ["回放历史", "✅", "❌", "✅"],
    ["延迟 / 事务消息", "❌", "⚠️", "✅"],
    ["最适合", "事件流、数据管道", "任务队列、复杂路由", "电商订单、定时取消"],
], ats=["流水账", "吞吐最高", "能回放", "路由", None], row_h=62, size=21)
s.say("RocketMQ 支持延迟消息和事务消息，适合电商交易，比如三十分钟没付款自动取消。")
s.add(C(640, 560, 640, 64, "事件驱动、要回放：Kafka　任务队列：RabbitMQ", icon="🧭", color=AMBER, size=22), at="电商交易")

# ---------------------------------------------------------------- 10. 什么时候选
s = v.scene("什么时候用事件", "必须马上知道结果的，别用")
s.say("什么时候用事件？先问：调用方必须马上知道结果吗？比如库存够不够，支付成没成功，那就同步调用。"
      "如果不用马上知道，再问要不要强一致，转账这种就别异步。剩下的，如果有多个订阅者或者要回放，就上 Kafka。")
s.tree({
    "q1": (640, 160, "必须马上知道结果？", "q"),
    "a1": (300, 300, "同步调用 + 超时熔断", "x"),
    "q2": (900, 300, "需要强一致？", "q"),
    "a2": (660, 440, "同步 + 分布式事务", "x"),
    "q3": (1000, 440, "多个订阅者 / 要回放？", "q"),
    "a3": (845, 575, "事件 + Kafka", "a"),
    "a4": (1095, 575, "RabbitMQ / 本地异步", "a"),
}, [("q1", "a1", "是"), ("q1", "q2", "否"), ("q2", "a2", "是"), ("q2", "q3", "否"), ("q3", "a3", "是"),
    ("q3", "a4", "否")],
    ats=["必须马上知道结果", "同步调用", "强一致", "转账", "多个订阅者", "上 Kafka", "上 Kafka"],
    w=235, h=58, size=19)
s.add(C(230, 470, 340, 120, "真实系统：混着用", "马上要结果的同步，其余发事件", "🔀", PURPLE, size=22),
      at="剩下的")

# ---------------------------------------------------------------- 11. 总结
s = v.scene("一句话总结")
s.say("同步调用是，我叫你做事，我等你做完。事件驱动是，我告诉大家发生了什么，你们看着办。")
s.add(C(380, 260, 460, 110, "同步调用", "我叫你做事，我等你做完", "📞", BLUE, size=26), at="同步调用")
s.add(C(900, 260, 460, 110, "事件驱动", "我说发生了什么，你们看着办", "📣", AMBER, size=26), at="事件驱动")
s.say("它用最终一致和流程不直观，换来了快、稳、松。记住三件事：消费者要幂等，存库和发事件要用 Outbox，必须马上知道结果的地方别用事件。")
s.bullets(330, 430, [("🔁", "消费者要幂等"), ("📤", "存库 + 发事件用 Outbox"), ("⏱️", "要马上知道结果的，别用事件")],
          ats=["幂等", "Outbox", "别用事件"], size=24, max_w=640, gap=56)

if __name__ == "__main__":
    v.main("../ch02-07-event-driven.mp4")
