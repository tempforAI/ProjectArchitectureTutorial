"""
第 4 章第 3 节视频：RabbitMQ 与 RocketMQ（约 4 分钟）

预览：python ch04_03_rabbitmq_rocketmq.py --preview /tmp/rabbit_p.png
生成：python ch04_03_rabbitmq_rocketmq.py ../ch04-03-rabbitmq-rocketmq.mp4
"""
from __future__ import annotations

from explainer import (AMBER, BLUE, GREEN, MUTED, ORANGE, PINK, PURPLE, RED, TEAL, Arrow, Bubble, Card, Code,
                       Emoji, Flow, Mark, Node, Panel, Pulse, Text, Video)

v = Video("第 4 章 · 常用工具", "4.3 RabbitMQ 与 RocketMQ", accent=ORANGE, accent2=BLUE)

# ---------------------------------------------------------------- 片头
v.cover("RabbitMQ 与 RocketMQ", "Kafka 之外的消息队列怎么选",
        "上一节讲了Kafka。这一节讲另外两位：路由最灵活的RabbitMQ，和为交易而生的RocketMQ。",
        ["🐰", "🚀", "📮", "⚖️"])

# ---------------------------------------------------------------- 1. 比喻
s = v.scene("先打个比方", "账本、分拣员、调度台")
s.say("如果说Kafka是后厨墙上的流水账本，那RabbitMQ就像传菜口的分拣员：服务员把单子交给他，他按墙上的规则，把单子放进各个档口的取单盘。")
w = s.add(Node(140, 330, "服务员", "💁", BLUE, w=160, h=140), at="服务员")
sorter = s.add(Node(470, 330, "分拣员", "🧑‍🔧", ORANGE, w=180, h=150, sub="交换机"), at="分拣员")
a = s.add(Arrow(w, sorter, color=BLUE, label="单子"), at="交给他")
s.add(Flow(a, color=BLUE, count=2, speed=0.6, icon="🧾", size=8), at="交给他")
trays = [("凉菜盘", "🥗", 190, GREEN), ("吧台盘", "🍹", 330, TEAL), ("经理盘", "👔", 470, PURPLE)]
for name, ic, y, col in trays:
    t = s.add(Card(860, y, 230, 90, name, "队列", ic, col, size=22), at="取单盘")
    ar = s.add(Arrow(sorter, t, color=col), at="取单盘")
    s.add(Flow(ar, color=col, count=1, speed=0.5), at="墙上的规则")
s.add(Text(1140, 330, "取走就扔掉", 22, MUTED), at="取单盘")
s.say("RocketMQ则像带预订和定时功能的中央调度台：可以先挂一张待确认的单子，也可以设一个三十分钟后的提醒。")
s.add(Bubble(470, 520, "预订单、定时提醒，专为交易设计", w=430, color=AMBER, icon="🚀", tail="up"), at="中央调度台")

# ---------------------------------------------------------------- 2. RabbitMQ 模型
s = v.scene("RabbitMQ 的模型", "交换机 → 绑定 → 队列")
s.say("RabbitMQ里，生产者永远只把消息发给交换机，消息上贴着一个路由键。交换机自己不存消息，它按绑定规则，把消息送进一个或多个队列。")
p = s.add(Node(130, 330, "生产者", "✍️", BLUE, w=160, h=140), at="生产者")
x = s.add(Node(430, 330, "交换机", "🔀", ORANGE, w=170, h=140), at="交换机")
ax = s.add(Arrow(p, x, color=BLUE, label="路由键"), at="路由键")
s.add(Flow(ax, color=BLUE, count=2, speed=0.6), at="路由键")
q1 = s.add(Card(760, 240, 220, 80, "队列 A", "", "📥", GREEN, size=22), at="一个或多个队列")
q2 = s.add(Card(760, 420, 220, 80, "队列 B", "", "📥", TEAL, size=22), at="一个或多个队列")
for q, lab in [(q1, "绑定 1"), (q2, "绑定 2")]:
    ar = s.add(Arrow(x, q, color=MUTED, label=lab), at="绑定规则")
    s.add(Flow(ar, color=AMBER, count=1, speed=0.45), at="一个或多个队列")
s.say("一个队列可以有多个消费者，轮流拿消息，做完一条确认一条，确认后消息就删除了。")
c1 = s.add(Card(1100, 240, 220, 80, "消费者 1", "", "🧑‍💻", GREEN, size=22), at="多个消费者")
c2 = s.add(Card(1100, 380, 220, 80, "消费者 2", "", "🧑‍💻", TEAL, size=22), at="多个消费者")
c3 = s.add(Card(1100, 500, 220, 80, "消费者 3", "", "🧑‍💻", TEAL, size=22), at="轮流拿消息")
s.add(Arrow(q1, c1, color=GREEN), at="多个消费者")
s.add(Flow(s.add(Arrow(q2, c2, color=TEAL), at="轮流拿消息"), color=TEAL, count=1, speed=0.5), at="轮流拿消息")
s.add(Flow(s.add(Arrow(q2, c3, color=TEAL), at="轮流拿消息"), color=TEAL, count=1, speed=0.5), at="确认一条")
s.add(Text(430, 520, "确认后删除，不能回放", 22, AMBER, bold=True), at="删除")

# ---------------------------------------------------------------- 3. topic 交换机
s = v.scene("四种交换机", "fanout · direct · topic · headers")
s.say("交换机有四种。fanout是广播，绑定的队列每个都发一份；direct要求路由键完全相等；最灵活的是topic，用通配符匹配。")
s.add(Card(210, 175, 330, 70, "fanout：广播", "", "📢", BLUE, size=22), at="fanout")
s.add(Card(210, 260, 330, 70, "direct：完全相等", "", "🎯", GREEN, size=22), at="direct")
s.add(Card(210, 345, 330, 70, "topic：通配符", "", "✳️", ORANGE, size=22), at="topic")
s.add(Card(210, 430, 330, 70, "headers：看消息头", "", "🏷️", MUTED, size=22), at="四种")
s.say("比如一条路由键是order点paid点cn的消息：所有支付的队列能收到，中国区的队列能收到，审计队列也能收到。")
tx = s.add(Node(640, 330, "topic 交换机", "✳️", ORANGE, w=190, h=140), at="路由键")
s.add(Bubble(640, 500, "order.paid.cn", w=210, color=AMBER, icon="✉️", tail="up"), at="路由键")
qs = [("order.paid.*", "所有支付", 200, GREEN), ("order.*.cn", "中国区", 330, TEAL), ("order.#", "审计：全部", 460, PURPLE)]
for bind, name, y, col in qs:
    q = s.add(Card(1060, y, 300, 90, name, "绑定 " + bind, "📥", col, size=22),
              at={"所有支付": "所有支付", "中国区": "中国区", "审计：全部": "审计队列"}[name])
    ar = s.add(Arrow(tx, q, color=col), at={"所有支付": "所有支付", "中国区": "中国区", "审计：全部": "审计队列"}[name])
    s.add(Flow(ar, color=col, count=1, speed=0.5, icon="✉️", size=7),
          at={"所有支付": "所有支付", "中国区": "中国区", "审计：全部": "审计队列"}[name])
s.add(Text(640, 590, "星号匹配一个单词，井号匹配任意多个", 22, MUTED), at="也能收到")

# ---------------------------------------------------------------- 4. 可靠投递三板斧
s = v.scene("消息怎么才不丢", "可靠投递三板斧")
s.say("要让RabbitMQ不丢消息，有三板斧。第一，生产者开启发布确认，并且加上mandatory，路由不到队列的消息会被退回，而不是悄悄丢掉。")
c1 = s.add(Card(240, 300, 340, 200, "发布确认 + 退回", "生产者 → broker", "📨", BLUE, layout="col", size=24),
           at="发布确认")
s.add(Bubble(240, 500, "确认了 ≠ 进了队列", w=260, color=RED, icon="⚠️", tail="up"), at="悄悄丢掉")
s.say("第二，交换机、队列和消息都要持久化，生产环境用仲裁队列。第三，消费者手动确认，处理成功了才确认。")
s.add(Card(640, 300, 340, 200, "持久化 + 仲裁队列", "broker 自己", "💾", GREEN, layout="col", size=24), at="持久化")
s.add(Card(1040, 300, 340, 200, "手动确认", "broker → 消费者", "✋", ORANGE, layout="col", size=24),
      at="手动确认")
s.add(Text(840, 500, "三处都配好，消息就不会丢", 24, GREEN, bold=True), at="处理成功了")

# ---------------------------------------------------------------- 5. 手动确认代码
s = v.scene("手动确认与死信", "失败了去哪")
JAVA = '''@RabbitListener(queues = "q.points", ackMode = "MANUAL")
public void onPoints(Message message, Channel channel) throws IOException {
    long tag = message.getMessageProperties().getDeliveryTag();
    try {
        JsonNode e = json.readTree(message.getBody());
        addPoints(e.get("userId").asLong(), e.get("amount").asLong());
        channel.basicAck(tag, false);           // 成功：确认，消息被删除
    } catch (Exception ex) {
        channel.basicNack(tag, false, false);   // 失败：拒绝，requeue = false
    }
}'''
s.say("看Java的积分消费者。处理成功调用basicAck，RabbitMQ才把消息删掉。")
code = s.add(Code(40, 125, 800, 300, JAVA, "java", "Listeners.java", size=16, type_speed=95), at=0.0)
s.focus(code, [6, 7], at="basicAck")
s.say("处理失败调用basicNack，最后一个参数requeue一定要是false。如果是true，一条毒消息会被无限次重新投递，CPU直接打满。")
s.focus(code, [8, 9], at="basicNack")
s.add(Card(1010, 200, 300, 90, "requeue = true", "毒消息无限重投", "🔁", RED, size=22), at="无限次")
s.add(Mark(1215, 200, ok=False, size=44), at="CPU直接打满")
s.say("配上死信交换机，被拒绝的消息就会进入死信队列，消息头里还记着它从哪来、为什么失败。")
dq = s.add(Card(1050, 440, 320, 90, "死信队列", "x-death：rejected", "🪦", PURPLE, size=22), at="死信队列")
ad = s.add(Arrow((840, 390), dq, color=PURPLE, label="被拒绝"), at="被拒绝的消息")
s.add(Flow(ad, color=PURPLE, count=1, speed=0.5, icon="☠️", size=7), at="死信队列")
s.add(Text(440, 500, "毒消息进死信，后面的消息照常处理", 22, GREEN, bold=True), at="为什么失败")

# ---------------------------------------------------------------- 6. 延迟队列（Python）
s = v.scene("延迟队列", "订单 30 分钟未付款自动取消")
s.say("电商最经典的需求：下单三十分钟不付款，自动取消。RabbitMQ没有原生的延迟消息，但可以用过期时间加死信交换机拼出来。")
o = s.add(Node(120, 230, "下单", "🛒", BLUE, w=150, h=120), at="下单")
dq = s.add(Card(420, 230, 270, 110, "q.order-delay", "TTL 30 分钟 · 没有消费者", "⏳", AMBER, size=21), at="过期时间")
tq = s.add(Card(760, 230, 250, 110, "q.order-timeout", "到点检查", "⏰", ORANGE, size=21), at="死信交换机")
chk = s.add(Card(1110, 230, 230, 110, "还没付？取消", "释放库存", "❎", RED, size=21), at="拼出来")
a1 = s.add(Arrow(o, dq, color=BLUE), at="下单")
s.add(Flow(a1, color=BLUE, count=1, speed=0.5, label="订单号"), at="三十分钟")
a2 = s.add(Arrow(dq, tq, color=AMBER, label="过期变死信"), at="死信交换机")
s.add(Flow(a2, color=AMBER, count=1, speed=0.35), at="拼出来")
s.add(Arrow(tq, chk, color=ORANGE), at="拼出来")
PY = '''delay_q = await ch.declare_queue(DELAY_Q, durable=True, arguments={
    "x-message-ttl": ORDER_TIMEOUT_MS,       # 每条消息最多存活多久
    "x-dead-letter-exchange": TIMEOUT_EX,    # 过期后转发到这里
    "x-dead-letter-routing-key": "timeout",
})

async def on_order_timeout(msg):
    if orders.get(order_id) == "UNPAID":      # 只取消没付款的
        orders[order_id] = "CANCELLED"'''
s.say("用Python声明这个队列：设置消息存活时间和死信交换机。超时消费者只取消还没付款的订单，已经付了的什么都不做。")
code = s.add(Code(80, 330, 820, 280, PY, "python", "main.py", size=16, type_speed=110), at=0.0)
s.focus(code, [2, 3], at="死信交换机")
s.focus(code, [8, 9], at="只取消")
s.add(Bubble(1100, 470, "缺点：一个队列只有一个延迟时间", w=380, color=RED, icon="⚠️"), at="什么都不做")

# ---------------------------------------------------------------- 7. RocketMQ 事务消息
s = v.scene("RocketMQ 事务消息", "写数据库和发消息，要么都成，要么都不成")
s.say("RocketMQ最有名的是事务消息。难题是：写订单和发消息是两个系统，写成功了消息没发出去，下游就永远不知道这个订单。")
os_ = s.add(Node(200, 330, "订单服务", "🧾", BLUE, w=170, h=140), at="写订单")
db = s.add(Node(200, 530, "订单表", "🗄️", TEAL, w=150, h=110), at="写订单")
mq = s.add(Node(640, 330, "RocketMQ", "🚀", ORANGE, w=180, h=140), at="RocketMQ")
down = s.add(Node(1080, 330, "积分服务", "🎁", GREEN, w=170, h=140), at="下游")
s.say("做法是先发一条半消息，下游看不到；再执行本地事务写订单表；成功就提交，半消息变成正常消息投递出去，失败就回滚删掉。")
a = s.add(Arrow(os_, mq, color=AMBER, label="① 半消息", curve=-0.25), at="半消息")
s.add(Flow(a, color=AMBER, count=1, speed=0.5), at="半消息")
s.add(Arrow(os_, db, color=TEAL, label="② 写订单"), at="本地事务")
a3 = s.add(Arrow(os_, mq, color=GREEN, label="③ 提交", curve=0.25), at="成功就提交")
s.add(Flow(a3, color=GREEN, count=1, speed=0.5), at="成功就提交")
a4 = s.add(Arrow(mq, down, color=GREEN, label="④ 投递"), at="投递出去")
s.add(Flow(a4, color=GREEN, count=2, speed=0.5), at="投递出去")
s.say("如果订单服务在提交前崩溃了，RocketMQ会主动回查：这个事务成功了没有？订单服务查一下数据库，有这条订单就提交。")
s.add(Bubble(640, 520, "回查：查数据库里有没有这个订单", w=380, color=PURPLE, icon="🔍", tail="up"), at="主动回查")

# ---------------------------------------------------------------- 8. RocketMQ 其他能力
s = v.scene("RocketMQ 还擅长什么", "延迟 · 顺序 · 重试")
s.say("除了事务消息，RocketMQ还原生支持延迟消息，五点零版本可以设任意时间，订单超时取消用它最省心。")
s.add(Card(330, 220, 520, 110, "定时消息", "5.x 任意时间 · 4.x 固定 18 档", "⏰", ORANGE, size=26), at="延迟消息")
s.add(Emoji(700, 220, "🛒", 56, float_amp=4), at="订单超时")
s.say("顺序消息：同一个订单的消息进同一个队列，按顺序消费。消费失败会自动重试十六次，还不行就进死信队列。")
s.add(Card(330, 360, 520, 110, "顺序消息", "同一订单 → 同一队列", "🔢", BLUE, size=26), at="顺序消息")
s.add(Card(330, 500, 520, 110, "自动重试 16 次", "然后进入 %DLQ% 死信队列", "🔁", RED, size=26), at="十六次")
s.add(Bubble(960, 360, "代价：部署更重，Java 生态最好", w=380, color=AMBER, icon="⚖️"), at="死信队列")

# ---------------------------------------------------------------- 9. 对比表
s = v.scene("三者对比", "")
s.say("把三者放在一起比。Kafka拼吞吐和回放，RabbitMQ拼路由和简单，RocketMQ拼事务消息和延迟消息这些业务功能。")
s.table(80, 140, [240, 300, 300, 280], ["", "Kafka", "RabbitMQ", "RocketMQ"],
        [["吞吐", "百万级 / 秒", "万级 / 秒", "十万级 / 秒"],
         ["消费后", "保留，可回放", "删除", "保留，可回放"],
         ["灵活路由", "❌", "✅", "⚠️"],
         ["延迟消息", "❌", "⚠️", "✅"],
         ["事务消息", "❌", "❌", "✅"],
         ["运维", "中", "低", "中"]],
        ats=["Kafka拼吞吐", "回放", "RabbitMQ拼路由", "延迟消息", "RocketMQ拼事务消息", "简单"], row_h=60, size=21)

# ---------------------------------------------------------------- 10. 决策树
s = v.scene("怎么选", "")
s.say("怎么选？量很小，就用Redis Stream或者数据库任务表；做日志、埋点、数据同步，选Kafka；要事务消息和海量延迟消息，选RocketMQ；要灵活路由和任务队列，选RabbitMQ。")
nodes = {
    "q1": (640, 160, "每秒只有几十条？", "q"),
    "a1": (240, 275, "Redis Stream / 任务表", "a"),
    "q2": (860, 275, "日志 · 埋点 · CDC · 回放？", "q"),
    "a2": (580, 395, "Kafka", "a"),
    "q3": (1060, 395, "要事务 / 海量延迟消息？", "q"),
    "a3": (830, 520, "RocketMQ", "a"),
    "a4": (1130, 520, "RabbitMQ", "a"),
}
edges = [("q1", "a1", "是"), ("q1", "q2", "否"), ("q2", "a2", "是"), ("q2", "q3", "否"), ("q3", "a3", "是"),
         ("q3", "a4", "否")]
s.tree(nodes, edges, ats=["量很小", "Redis Stream", "日志", "选Kafka", "要事务消息", "选RocketMQ", "选RabbitMQ"],
       w=290, h=58, size=19)

# ---------------------------------------------------------------- 11. 总结
s = v.scene("一句话总结", "")
s.say("最后一个建议：一个公司里消息系统别超过两种，常见组合是Kafka管数据管道，RabbitMQ或者RocketMQ管业务消息。")
s.add(Card(380, 250, 460, 130, "Kafka", "日志 · 埋点 · CDC · 流计算", "📒", PURPLE, size=28), at="Kafka管数据管道")
s.add(Text(640, 250, "+", 48, MUTED, bold=True), at="RabbitMQ或者")
s.add(Card(900, 250, 460, 130, "RabbitMQ / RocketMQ", "订单 · 支付 · 任务 · 延迟", "🐰", ORANGE, size=26),
      at="管业务消息")
s.say("记住三件事：确认了不等于进了队列；失败不要无限重投；消费者永远要幂等。代码在仓库里，一条命令就能跑。")
s.bullets(330, 440, [("📨", "确认了 ≠ 进了队列，要开 mandatory"), ("🪦", "失败 requeue = false，进死信"),
                     ("🛡️", "消费者永远要幂等")],
          ats=["确认了不等于", "失败不要", "幂等"], size=23, gap=52, max_w=700)

if __name__ == "__main__":
    v.main("../ch04-03-rabbitmq-rocketmq.mp4")
