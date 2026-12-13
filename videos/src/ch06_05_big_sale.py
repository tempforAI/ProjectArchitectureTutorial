"""
第 6 章第 5 节视频：大促来了，限流、熔断、降级（约 4 分钟）

预览：python ch06_05_big_sale.py --preview /tmp/ch6_p.png
生成：python ch06_05_big_sale.py ../ch06-05-big-sale.mp4
"""
from __future__ import annotations

from explainer import (AMBER, BLUE, GREEN, MUTED, ORANGE, PINK, PURPLE, RED, TEAL, Arrow, Bars, Bubble, Card,
                       Code, Counter, Flow, Mark, Node, Pulse, Text, Video)

v = Video("第 6 章 · 贯穿实战", "6.5 限流、熔断、降级", accent=RED, accent2=AMBER)

# ---------------------------------------------------------------- 片头
v.cover("大促来了：限流、熔断、降级", "电商下单系统的十年演进 · 第 5 步",
        "第七年，第一次大促。零点一到，系统挂了二十五分钟。这一节，我们给系统装上保险丝。",
        ["🎉", "🚦", "🔌", "🛡️"])

# ---------------------------------------------------------------- 1. 事故
s = v.scene("零点发生了什么", "一次事故复盘")
s.say("零点开抢，下单请求从每秒两百涨到每秒一万。系统的容量，只有每秒两千五。")
s.add(Counter(260, 230, 200, 10000, size=60, color=RED, fmt="{:.0f} 单/秒"), at="每秒一万")
s.add(Text(260, 310, "容量只有 2500 单/秒", 24, MUTED), at="容量")
s.say("一个爆款的库存行被几千个请求抢，库存服务从五毫秒变成三秒。订单服务的线程全卡在等它，商品服务也被拖住。")
steps = [("📦", "库存服务", "5 ms → 3 秒", RED, "库存服务从"),
         ("🧾", "订单服务", "200 个线程全在等", ORANGE, "订单服务的线程"),
         ("🛍️", "商品服务", "详情页也打不开", AMBER, "商品服务也")]
for i, (ic, name, sub, col, at) in enumerate(steps):
    s.add(Card(860, 180 + i * 110, 520, 90, name, sub=sub, icon=ic, color=col, size=24, layout="row"), at=at)
s.say("最后网关连接耗尽，整站五零二，挂了二十五分钟。这种一个慢拖垮一串的连锁反应，叫雪崩。")
s.add(Card(860, 510, 520, 90, "网关：整站 502", sub="挂了 25 分钟", icon="💥", color=RED, size=24, layout="row"),
      at="整站")
s.add(Text(300, 480, "雪崩", 64, RED, bold=True), at="雪崩")

# ---------------------------------------------------------------- 2. 雪崩为什么
s = v.scene("为什么光有超时不够", "白等也要占着线程")
s.say("上一节每个调用都设了超时。可超时只保证不会无限等，每个请求还是要白等八百毫秒。")
gw = s.add(Node(180, 330, "网关", "🚪", AMBER, w=150, h=120), at="上一节")
od = s.add(Node(520, 330, "订单服务", "🧾", ORANGE, w=170, h=120), at="上一节")
inv = s.add(Node(900, 330, "库存服务", "📦", RED, w=170, h=120, sub="3 秒才回"), at="超时")
a1 = s.add(Arrow(gw, od, color=MUTED), at="上一节")
a2 = s.add(Arrow(od, inv, color=RED, label="每次白等 800 ms"), at="白等")
s.add(Flow(a2, icon="⏳", count=3, speed=0.3, size=10), at="白等")
s.say("流量一大，白等的请求把线程占光，新请求进不来，故障就沿着调用链往上传。")
s.add(Flow(a1, icon="🧍", count=4, speed=0.2, size=10), at="占光")
s.add(Pulse((520, 330, 95, 70), color=RED, duration=4), at="进不来")
s.add(Pulse((180, 330, 85, 70), color=RED, duration=3), at="往上传")
s.add(Bubble(640, 540, "超时只能保证不无限等，不能保证不白等", w=560, icon="⚠️", tail=None, color=AMBER),
      at="往上传")

# ---------------------------------------------------------------- 3. 比喻
s = v.scene("先打个比方", "节假日排长队")
s.say("餐厅国庆节排长队，老板想了四个办法。门口发号，后厨一小时出三百份，就只发三百个号。")
tips = [("🎫", "门口发号", "限流", BLUE, "门口发号"),
        ("🪧", "挂牌暂停供应", "熔断", RED, "挂个牌子"),
        ("🍉", "只做招牌菜", "降级", GREEN, "只做招牌菜"),
        ("🎟️", "特价菜先发券", "秒杀削峰", PURPLE, "先发五十张券")]
for i, (ic, name, sub, col, at) in enumerate(tips):
    if i == 1:
        s.say("烤鸭炉坏了就挂个牌子，五分钟内不派单。人手不够就只做招牌菜。限量特价菜，先发五十张券，凭券领。")
    s.add(Card(330 + (i % 2) * 620, 230 + (i // 2) * 170, 540, 130, name, sub=sub, icon=ic, color=col, size=28),
          at=at)

# ---------------------------------------------------------------- 4. 四道保险丝在哪
s = v.scene("四道保险丝", "各装在哪一层")
s.say("对应到系统里：限流装在网关，熔断和降级装在每一个调用别人的地方，秒杀换一种处理方式。")
gw = s.add(Node(170, 340, "网关", "🚪", BLUE, w=150, h=120, sub="限流"), at="限流装在网关")
pd = s.add(Node(520, 220, "商品服务", "🛍️", AMBER, w=170, h=110), at="熔断和降级")
od = s.add(Node(520, 460, "订单服务", "🧾", ORANGE, w=170, h=110), at="熔断和降级")
inv = s.add(Node(920, 340, "库存服务", "📦", TEAL, w=160, h=100), at="每一个调用")
rec = s.add(Node(920, 190, "推荐服务", "🎯", PINK, w=160, h=100), at="每一个调用")
rd = s.add(Node(920, 490, "Redis + Kafka", "⚡", PURPLE, w=200, h=100, sub="秒杀"), at="秒杀")
s.add(Arrow(gw, pd, color=MUTED), at="限流装在网关")
s.add(Arrow(gw, od, color=MUTED), at="限流装在网关")
s.add(Arrow(pd, inv, color=RED, label="熔断"), at="每一个调用")
s.add(Arrow(pd, rec, color=RED, label="熔断 + 降级"), at="每一个调用")
s.add(Arrow(od, inv, color=RED, label="熔断"), at="每一个调用")
s.add(Arrow(od, rd, color=PURPLE), at="秒杀")
s.say("工具上，网关用 Spring Cloud Gateway 自带的限流，熔断用 Resilience4j，也可以选 Sentinel。")
s.add(Bubble(640, 590, "Spring Cloud Gateway · Resilience4j · Sentinel", w=560, icon="🧰", tail=None, color=BLUE),
      at="工具上")

# ---------------------------------------------------------------- 5. 限流
s = v.scene("限流", "网关上的令牌桶")
s.say("限流用令牌桶。桶里每秒补二十个令牌，最多攒四十个，每个请求拿走一个，拿不到就返回四二九。")
s.add(Node(220, 300, "令牌桶", "🪣", BLUE, w=180, h=140, sub="放在 Redis 里"), at="令牌桶")
s.add(Card(220, 470, 300, 70, "每秒补 20 个", icon="➕", color=GREEN, size=22, layout="row"), at="每秒补")
s.add(Card(220, 550, 300, 70, "最多攒 40 个", icon="📦", color=AMBER, size=22, layout="row"), at="最多攒")
s.say("实测两百个请求同时到，放进去四十七个，一百五十三个在网关就被挡回，平均三十毫秒。")
s.add(Bars(500, 230, [("放进去", 47, GREEN), ("被挡回 429", 153, RED)], max_value=200, length=480,
           label_w=170, unit=" 个", bar_h=50, gap=80, size=24), at="放进去")
s.add(Text(820, 420, "被挡的请求根本没到订单服务", 26, GREEN, bold=True), at="三十毫秒")
s.say("阈值不能拍脑袋，要压测出容量，取百分之七十到八十。")
s.add(Card(820, 520, 560, 76, "阈值 = 压测容量 × 70% ~ 80%", icon="📏", color=PURPLE, size=24, layout="row"),
      at="压测出容量")

# ---------------------------------------------------------------- 6. 熔断
s = v.scene("熔断", "三种状态")
s.say("熔断器平时是关闭状态，正常放行。最近十次里失败或者慢调用过半，就打开。")
cl = s.add(Node(220, 260, "CLOSED", "🟢", GREEN, w=180, h=110, sub="正常放行"), at="关闭状态")
op = s.add(Node(640, 260, "OPEN", "🔴", RED, w=180, h=110, sub="直接降级"), at="打开")
hf = s.add(Node(430, 480, "HALF_OPEN", "🟡", AMBER, w=200, h=110, sub="放 2 个试探"), at=0.99)
s.add(Arrow(cl, op, color=RED, label="失败过半"), at="就打开")
s.say("打开以后五秒内根本不去请求对方。五秒后放两个请求试探，成功就关闭，失败再打开。")
s.add(Arrow(op, hf, color=AMBER, label="等 5 秒"), at="五秒后")
s.add(Arrow(hf, cl, color=GREEN, label="试探成功"), at="成功就关闭")
s.say("实测库存服务卡两秒：前五次每次白等八百毫秒，熔断以后每次七毫秒。")
s.add(Bars(800, 230, [("熔断前", 813, RED), ("熔断后", 7, GREEN)], max_value=850, length=220,
           label_w=120, unit=" ms", bar_h=46, gap=80, size=22), at="前五次")
s.add(Counter(1020, 450, 813, 7, size=56, color=GREEN, fmt="{:.0f} ms"), at="七毫秒")

# ---------------------------------------------------------------- 7. 熔断的坑
s = v.scene("熔断的三个坑", "示例代码都处理了")
s.say("第一个坑：库存不足是正常的业务结果，不能算进失败率。不然秒杀卖光以后，熔断器会以为库存服务挂了。")
s.add(Card(640, 200, 900, 100, "库存不足不算失败", sub="ignore-exceptions: ApiException", icon="🙅", color=ORANGE,
           size=26), at="第一个坑")
s.say("第二个：熔断时请求根本没发出去，对方什么都没做，不需要补偿。第三个：补偿不走熔断器，熔断了也要试一次。")
s.add(Card(640, 330, 900, 100, "熔断 = 没发请求，不用补偿", sub="BreakerOpenException：直接取消订单", icon="🚫",
           color=BLUE, size=26), at="第二个")
s.add(Card(640, 460, 900, 100, "补偿不走熔断器", sub="还库存：熔断了也要试一次", icon="↩️", color=TEAL, size=26),
      at="第三个")
s.add(Text(640, 590, "先超时，再熔断，最后降级", 30, AMBER, bold=True), at=0.98)

# ---------------------------------------------------------------- 8. 降级
s = v.scene("降级", "想清楚什么可以不要")
s.say("降级要先分级。下单和支付绝不降级；库存数量可以简化；推荐、评论随时可以关。")
lv = [("🔒", "核心：下单、支付", "宁可排队，绝不降级", RED, "绝不降级"),
      ("✂️", "重要：库存数量", "显示暂时无法获取", AMBER, "可以简化"),
      ("💤", "非核心：推荐、评论", "兜底数据或直接隐藏", GREEN, "随时可以关")]
for i, (ic, name, sub, col, at) in enumerate(lv):
    s.add(Card(330, 200 + i * 120, 520, 96, name, sub=sub, icon=ic, color=col, size=24, layout="row"), at=at)
s.say("实测推荐服务卡一点五秒，详情页只多等零点三秒，推荐换成默认热门。五次以后推荐也熔断，又回到几毫秒。")
s.add(Bars(700, 220, [("推荐本身", 1500, RED), ("详情页多等", 300, AMBER), ("熔断后", 7, GREEN)],
           max_value=1500, length=250, label_w=150, unit=" ms", bar_h=42, gap=70, size=20), at="一点五秒")
s.add(Bubble(950, 480, "推荐位换成「默认热门」", w=380, icon="🔥", tail=None, color=GREEN), at="默认热门")
s.say("大促前，还可以把降级开关放进 Nacos，零点前手动关掉推荐，不用发版。")
s.add(Card(950, 570, 440, 60, "Nacos 降级开关", icon="🎚️", color=BLUE, size=22, layout="row"), at="Nacos")

# ---------------------------------------------------------------- 9. 秒杀
s = v.scene("秒杀", "Redis 预扣 + Kafka 异步落库")
s.say("秒杀不能让一千个人去抢数据库的同一行。先在 Redis 里用一段 Lua 脚本判断：还有没有，这个人抢过没有。")
user = s.add(Node(130, 300, "1000 人", "👥", PINK, w=150, h=120), at="一千个人")
rd = s.add(Node(450, 300, "Redis", "⚡", RED, w=160, h=120, sub="Lua 原子扣名额"), at="Lua")
a1 = s.add(Arrow(user, rd, color=PINK), at="一千个人")
s.add(Flow(a1, icon="🧍", count=5, speed=0.8, size=9), at="一段 Lua")
s.say("抢到的人立刻收到排队中，同时发一条消息到 Kafka。消费者按数据库能承受的速度，一条条建订单。")
k = s.add(Node(780, 300, "Kafka", "📮", PURPLE, w=150, h=120, sub="只有 50 条"), at="Kafka")
a2 = s.add(Arrow(rd, k, color=PURPLE, label="抢到的"), at="Kafka")
s.add(Flow(a2, icon="🎟️", count=2, speed=0.4, size=9), at="发一条消息")
db = s.add(Node(1100, 300, "建订单", "🗄️", TEAL, w=150, h=120, sub="一条条来"), at="消费者")
s.add(Arrow(k, db, color=TEAL), at="消费者")
s.add(Card(450, 470, 300, 66, "202：排队中", icon="⏳", color=AMBER, size=22, layout="row"), at="排队中")
s.say("实测一千人抢五十个，正好五十人抢到，两秒半全部落库，库存是零，一个不多卖。")
s.add(Card(900, 500, 520, 100, "1000 人抢 50 个", sub="抢到 50 · 2.6 秒落库 · 库存 0", icon="✅", color=GREEN,
           size=26), at="正好五十人")

# ---------------------------------------------------------------- 10. 监控 + 代价 + 早晚
s = v.scene("监控与代价", "看得见才管得住")
s.say("保险丝跳了你得知道。用 Prometheus 采集，Grafana 看大盘：QPS、四二九比例、熔断器状态、Kafka 积压。")
for i, (ic, txt, col, at) in enumerate([("📈", "QPS、P99、错误率", BLUE, "QPS"),
                                        ("🚦", "429 比例", ORANGE, "四二九"),
                                        ("🔌", "熔断器状态", RED, "熔断器状态"),
                                        ("📮", "Kafka 积压 lag", PURPLE, "Kafka 积压")]):
    s.add(Card(330, 190 + i * 75, 520, 62, txt, icon=ic, color=col, size=22, layout="row"), at=at)
s.say("代价是一部分用户会被拒绝，秒杀变成最终一致，参数每次大促前都要压测重调。")
s.add(Card(950, 220, 460, 100, "代价", sub="有人被 429 · 最终一致 · 参数要调", icon="💸", color=AMBER, size=26),
      at="代价")
s.say("超时、熔断、降级几乎没有太早，拆服务时就该做。限流阈值和秒杀架构，要等真实流量来定。")
s.add(Card(950, 400, 460, 90, "现在就做", sub="超时 · 熔断 · 降级", icon="✅", color=GREEN, size=24), at="没有太早")
s.add(Card(950, 520, 460, 90, "等信号再做", sub="限流阈值 · 秒杀架构", icon="⏳", color=BLUE, size=24),
      at="真实流量")

# ---------------------------------------------------------------- 11. 工具 + 总结
s = v.scene("工具点名与总结", "下一节：回顾十年")
s.say("点名的工具：Spring Cloud Gateway 限流，Resilience4j 和 Sentinel 熔断，Redis 加 Kafka 做秒杀，Prometheus 加 Grafana 监控。")
tools = [("🚪", "Spring Cloud Gateway", "令牌桶限流", BLUE, "Spring Cloud"),
         ("🔌", "Resilience4j / Sentinel", "熔断、降级", RED, "Resilience4j"),
         ("⚡", "Redis + Kafka", "秒杀削峰", PURPLE, "Redis"),
         ("📈", "Prometheus + Grafana", "监控告警", AMBER, "Prometheus")]
for i, (ic, name, sub, col, at) in enumerate(tools):
    s.add(Card(340 + (i % 2) * 600, 180 + (i // 2) * 110, 520, 90, name, sub=sub, icon=ic, color=col, size=22,
               layout="row"), at=at)
s.say("一句话总结：限流挡住超量，熔断不再白等，降级保住核心。下一节，我们回头看这十年，每一步为什么在那个时候做。")
s.add(Text(640, 430, "限流挡住超量，熔断不再白等，降级保住核心", 30, RED, bold=True), at="一句话")
s.add(Card(640, 550, 560, 90, "下一节：6.6 回顾", sub="每一步为什么在那个时候做", icon="🧭", color=AMBER, size=26),
      at="下一节")

if __name__ == "__main__":
    v.main("../ch06-05-big-sale.mp4")
