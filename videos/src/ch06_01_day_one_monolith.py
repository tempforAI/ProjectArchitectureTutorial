"""
第 6 章第 1 节视频：第一天，一个单体就够了（约 4 分钟）

预览：python ch06_01_day_one_monolith.py --preview /tmp/ch6_p.png
生成：python ch06_01_day_one_monolith.py ../ch06-01-day-one-monolith.mp4
"""
from __future__ import annotations

import sys

from explainer import (AMBER, BLUE, GREEN, MUTED, ORANGE, PINK, PURPLE, RED, TEAL, Arrow, Bars, Bubble, Card,
                       Code, Counter, Emoji, Flow, Mark, Node, Panel, Pulse, Text, Video)

v = Video("第 6 章 · 贯穿实战", "6.1 第一天：单体", accent=AMBER, accent2=BLUE)

# ---------------------------------------------------------------- 片头
v.cover("第一天：一个单体就够了", "电商下单系统的十年演进 · 第 1 步",
        "第六章，我们跟着同一个电商下单系统，从创业第一天走到第十年。每走一步，都回答四个问题："
        "出现了什么信号，有哪些选项，为什么选它，付出了什么代价。这一节，是第一天。",
        ["🍜", "🧑‍🍳", "🧊", "📦"])

# ---------------------------------------------------------------- 1. 比喻：小面馆
s = v.scene("先打个比方", "街角的小面馆")
s.say("想象你开了一家小面馆。客人点一碗牛肉面，你从冰柜拿面拿肉，下锅出锅，再收钱。一个人，一个厨房，全部搞定。")
guest = s.add(Node(150, 270, "客人", "🧑", BLUE, w=150, h=130), at="客人")
boss = s.add(Node(440, 270, "老板掌勺", "🧑‍🍳", AMBER, w=170, h=130), at="你从冰柜")
fridge = s.add(Node(730, 270, "一个冰柜", "🧊", TEAL, w=170, h=130), at="冰柜")
a1 = s.add(Arrow(guest, boss, label="点面", color=MUTED), at="点一碗")
a2 = s.add(Arrow(boss, fridge, label="拿面拿肉", both=True, color=MUTED), at="拿面拿肉")
s.add(Flow(a1, icon="🍜", count=2, speed=0.45, size=9), at="下锅出锅")
s.add(Bubble(1030, 250, "一个人一个厨房，全部搞定", w=330, icon="💪", tail="left"), at="全部搞定")

s.say("这时有人劝你学大酒楼，设采购部、凉菜间、热菜间，用对讲机互相联系。可你一天只卖一百碗面，这么搞纯属给自己找麻烦。")
big = s.add(Panel(470, 500, 800, 170, "大酒楼的做法", RED, dashed=True), at="大酒楼")
reds = [s.add(Card(185 + i * 190, 510, 170, 80, name, icon=ic, color=RED, size=22), at=0.25 + i * 0.08)
        for i, (ic, name) in enumerate([("🛒", "采购部"), ("🥗", "凉菜间"), ("🔥", "热菜间"), ("📻", "对讲机")])]
reds.append(s.add(Mark(1010, 505, ok=False, size=80), at="找麻烦"))

s.say("不过，聪明的老板会做一件小事：冰柜里分格子，肉、面、菜各放一格，贴好标签。将来请了帮手，一看就知道东西在哪。")
s.hide(big, at=0.0)
for el in reds:
    s.hide(el, at=0.0)
s.add(Panel(470, 505, 800, 160, "冰柜分格子 = 模块化", GREEN), at="分格子")
for i, (ic, name) in enumerate([("🥩", "肉"), ("🍜", "面"), ("🥬", "菜"), ("🏷️", "贴标签")]):
    s.add(Card(185 + i * 190, 515, 170, 80, name, icon=ic, color=GREEN, size=24), at=0.3 + i * 0.1)
s.add(Mark(1010, 505, ok=True, size=80), at="请了帮手")

# ---------------------------------------------------------------- 2. 约束和量级
s = v.scene("第一天的现实", "约束决定答案")
s.say("回到真实的电商业务。团队只有三个后端，两个月内必须上线，钱也不多，需求每周都在变。")
s.bullets(70, 190, [("👩‍💻", "3 个后端，都熟悉 Java"), ("⏰", "2 个月内必须上线"), ("💰", "天使轮，预算很紧"),
                    ("🔄", "探索期，需求每周都变")],
          ats=["三个后端", "两个月", "钱也不多", "每周都在变"], size=26, gap=68, max_w=420)
s.say("估算一下量级：日活五千，每人每天四十次请求，高峰系数取五，峰值大约只有十二 QPS。")
s.add(Card(890, 200, 640, 90, "5000 × 40 ÷ 86400 × 5", sub="日活 × 每人请求数 ÷ 一天的秒数 × 峰值系数", icon="🧮",
           color=BLUE, size=26), at="估算")
s.add(Text(760, 300, "峰值 QPS ≈", 30, MUTED), at="峰值")
s.add(Counter(930, 300, 0, 12, size=56, color=AMBER), at="十二")
s.say("一台普通服务器加一个 MySQL，就能扛住几百 QPS。我们离瓶颈，还差了好几十倍。")
s.add(Bars(600, 420, [("第一天峰值", 12, AMBER), ("单机能扛", 333, GREEN)], length=360, label_w=170, unit=" QPS",
           bar_h=40, gap=70, size=22), at="几百")
s.add(Bubble(1000, 565, "先算量级，很多争论自动消失", w=380, icon="💡", tail=None, color=GREEN), at="好几十倍")

# ---------------------------------------------------------------- 3. 选项打分
s = v.scene("有哪些选项", "加权打分")
s.say("有五个选项：直接用开店工具、随手写一个单体、模块化单体、微服务，还有 Serverless。用第一章的加权打分表比一比。")
tb = s.table(80, 140, [240, 160, 130, 150, 160, 170],
             ["方案", "上线速度", "成本", "可定制", "好扩展", "加权总分"],
             [["开店工具", "5", "4", "1", "1", "66"],
              ["随手单体", "5", "5", "5", "2", "89"],
              ["模块化单体", "4", "5", "5", "4", "88"],
              ["微服务", "2", "2", "5", "5", "56"],
              ["Serverless", "3", "4", "4", "3", "63"]],
             ats=["开店工具", "随手写", "模块化单体", "微服务", "Serverless"], row_h=58, size=23,
             header_color=AMBER, highlight_col=5)
s.say("开店工具改不动下单流程，微服务三个人根本维护不过来。随手单体和模块化单体几乎一样高，"
      "我们选模块化单体：用一点点自律，换一个将来能平滑拆分的结构。")
s.add(Mark(1060, 227, ok=False, size=44), at="改不动")
s.add(Mark(1060, 401, ok=False, size=44), at="维护不过来")
s.add(Pulse((535, 343, 455, 29), color=GREEN, duration=6), at="我们选")
s.add(Mark(1060, 343, ok=True, size=50), at="我们选")
s.add(Text(640, 520, "多守一点规矩，一年后不用推倒重来", 28, GREEN, bold=True), at="平滑拆分")

# ---------------------------------------------------------------- 4. 架构图
s = v.scene("设计", "一个应用，五个模块，一个数据库")
s.say("设计很简单：一个应用，一个 MySQL。应用里按业务分成五个模块：商品、库存、订单、支付和履约。")
app = s.add(Panel(640, 345, 640, 400, "单体应用", AMBER), at="一个应用")
cat = s.add(Card(470, 240, 200, 70, "商品", icon="🛍️", color=BLUE, size=24), at="商品")
inv = s.add(Card(470, 400, 200, 70, "库存", icon="📦", color=TEAL, size=24), at="库存")
odr = s.add(Card(800, 240, 200, 70, "订单", icon="🧾", color=PURPLE, size=24), at="订单")
pay = s.add(Card(800, 400, 200, 70, "支付", icon="💳", color=PINK, size=24), at="支付")
ful = s.add(Card(640, 505, 280, 70, "履约", sub="积分 · 短信 · 物流", icon="🚚", color=ORANGE, size=24), at="履约")
db = s.add(Node(1150, 345, "MySQL", "🗄️", GREEN, w=150, h=130, sub="一个库"), at="MySQL")
s.add(Arrow(app, db, color=GREEN, width=4), at="MySQL")
s.say("两条规矩：模块之间只调用对方的服务，不直接改别人的表；依赖不能绕成一个圈。这就是冰柜里的格子。")
s.add(Arrow(odr, cat, color=MUTED), at="只调用")
s.add(Arrow(odr, inv, color=MUTED), at="只调用")
s.add(Arrow(cat, inv, color=MUTED), at="对方的服务")
s.add(Arrow(pay, odr, color=MUTED), at="不直接改")
s.add(Arrow(pay, ful, color=MUTED), at="别人的表")
s.add(Bubble(1130, 540, "只调服务，不改别人的表", w=200, size=18, icon="🧱", tail=None), at="冰柜里的格子")
s.say("用户下单，支付平台回调，都进同一个应用，所有数据都存在同一个数据库里。")
user = s.add(Node(130, 240, "用户", "🧑", BLUE, w=140, h=120), at="用户下单")
pp = s.add(Node(130, 450, "支付平台", "🏦", PINK, w=140, h=120), at="支付平台")
u_ar = s.add(Arrow(user, cat, color=BLUE), at="用户下单")
p_ar = s.add(Arrow(pp, pay, color=PINK, curve=0.08), at="回调")
s.add(Flow(u_ar, count=2, speed=0.5, color=BLUE), at="用户下单")
s.add(Flow(p_ar, count=2, speed=0.4, color=PINK, icon="💰"), at="回调")

# ---------------------------------------------------------------- 5. 防超卖
s = v.scene("关键代码一", "一条 SQL 防超卖")
s.say("第一段关键代码是扣库存。错误的写法是先查库存，够了再扣。两步之间有空隙，几个人同时下单，就会超卖。")
wrong = s.add(Card(330, 200, 560, 90, "先查：还剩 1 件 → 再扣", sub="两个人同时看到「还剩 1 件」，都扣成功了", icon="⚠️",
                   color=RED, size=24), at="错误的写法")
neg = s.add(Counter(820, 200, 1, -1, size=54, color=RED, fmt="库存 {:.0f}"), at="超卖")
s.say("正确的写法，是一条带条件的 UPDATE：库存大于等于购买数量，才扣。数据库会给这一行加锁，大家排队执行。")
s.hide(wrong, at=0.0)
s.hide(neg, at=0.0)
code = s.add(Code(60, 270, 720, 250, """public boolean deduct(long productId, int quantity) {
    // 检查和扣减合成一条 SQL，数据库给这一行加锁
    int rows = jdbc.update(
        "UPDATE inventory SET stock = stock - ? " +
        "WHERE product_id = ? AND stock >= ?",
        quantity, productId, quantity);
    return rows == 1;   // 0 行 = 库存不够
}""", "java", "InventoryService.java", size=17, type_speed=70), at="一条带条件")
s.focus(code, [5], at="大于等于")
s.focus(code, [7], at="排队执行")
s.say("实测三十个人同时抢十双限量球鞋，恰好十个人成功，库存停在零，不会变成负数。")
s.add(Emoji(900, 340, "👟", 90, float_amp=4), at="十双")
s.add(Text(1050, 320, "30 人抢 10 双", 26, MUTED), at="三十个人")
s.add(Counter(1000, 420, 10, 0, size=56, color=GREEN, fmt="库存 {:.0f}"), at="库存停在零")
s.add(Mark(1160, 420, ok=True, size=60), at="不会变成负数")
s.add(Text(1000, 500, "成功 10 · 库存不足 20", 24, GREEN), at="恰好十个人")

# ---------------------------------------------------------------- 6. 事务 + 幂等
s = v.scene("关键代码二", "事务与幂等")
s.say("下单时，扣库存和建订单放在同一个数据库事务里，要么都成功，要么都不发生。这是单体加单库最大的福利。")
tx = s.add(Panel(330, 250, 560, 190, "一个事务", GREEN), at="同一个数据库事务")
s.add(Card(200, 260, 220, 80, "扣库存", icon="📦", color=TEAL, size=24), at="扣库存")
s.add(Card(460, 260, 220, 80, "建订单", icon="🧾", color=PURPLE, size=24), at="建订单")
s.add(Bubble(980, 250, "要么都成功，要么都不发生", w=360, icon="🤝", tail="left", color=GREEN), at="要么都成功")
s.say("支付回调必须幂等。支付平台没收到你的成功应答，就会重发。我们把状态等于待支付当作更新的条件，"
      "第二次回调影响零行，直接返回成功，积分不会加两次。")
s.hide(tx, at=0.0)
code = s.add(Code(60, 380, 760, 225, """def mark_paid(conn, order_id, trade_no) -> bool:
    res = conn.execute(text(
        "UPDATE orders SET status = 'PAID', trade_no = :n "
        "WHERE id = :i AND status = 'UNPAID'"), ...)
    return res.rowcount == 1   # 第二次回调：0 行

if not orders.mark_paid(conn, order_id, trade_no):
    return {"duplicate": True}  # 已处理过，直接返回成功""", "python", "orders.py · payment.py", size=16,
                     type_speed=80), at="必须幂等")
s.focus(code, [4], at="更新的条件")
s.focus(code, [5, 7, 8], at="影响零行")
pp = s.add(Node(960, 440, "支付平台", "🏦", PINK, w=150, h=120), at="重发")
s.add(Bubble(1120, 380, "没收到应答，再发一次", w=230, size=18, icon="🔁", tail="down"), at="重发")
s.add(Text(1050, 560, "积分只加一次", 26, GREEN, bold=True), at="不会加两次")

# ---------------------------------------------------------------- 7. 埋下的雷
s = v.scene("第一天的代价", "有意识地埋下几颗雷")
s.say("第一天的设计，也埋下了几颗雷。最明显的是支付回调：要同步调用短信和物流，一次要八百多毫秒。")
s.add(Bars(140, 200, [("加积分", 1, GREEN), ("发短信", 302, AMBER), ("建物流单", 505, RED)], max_value=520,
           length=520, label_w=170, unit=" ms", bar_h=40, gap=62, size=22), at="支付回调")
s.add(Counter(1050, 260, 0, 813, size=58, color=RED, fmt="{:.0f} ms"), at="八百多毫秒")
s.add(Text(1050, 320, "支付回调总耗时", 22, MUTED), at="八百多毫秒")
s.say("另外，商品详情每次都查数据库，所有模块也只能一起发布。")
for i, (ic, txt, nxt, col) in enumerate([("🐢", "支付回调同步做完所有事", "6.3 异步", RED),
                                         ("🗄️", "商品详情每次都查库", "6.2 缓存", AMBER),
                                         ("🚢", "所有模块一起发布", "6.4 拆分", PURPLE),
                                         ("🔒", "秒杀全挤在一行库存上", "6.5 预扣", TEAL)]):
    y = 410 + i * 52
    s.add(Card(380, y, 600, 44, txt, icon=ic, color=col, size=20, layout="row"), at=0.1 + i * 0.2)
s.say("现在每天只有三百单，这些都不是问题。关键是，每颗雷都有对应的升级路线，而且都不用推倒重来。")
for i, nxt in enumerate(["6.3 异步", "6.2 缓存", "6.4 拆分", "6.5 预扣"]):
    y = 410 + i * 52
    s.add(Arrow((690, y), (850, y), color=GREEN), at=0.3 + i * 0.12)
    s.add(Card(940, y, 160, 44, nxt, color=GREEN, size=20), at=0.35 + i * 0.12)

# ---------------------------------------------------------------- 8. 什么时候离开
s = v.scene("什么时候迈出下一步", "看信号，不看感觉")
s.say("什么时候该离开这一步？先问有没有监控数据证明问题真的存在，没有就先接监控。再查慢查询，缺索引就先加索引。"
      "最后看瓶颈在哪：读多热点集中，加缓存；接口里夹着能晚点做的事，上消息队列；人多发布冲突，就拆服务；流量有尖峰，做限流熔断。")
nodes = {
    "q1": (640, 160, "有监控数据证明问题吗？", "q"),
    "n1": (300, 275, "先接 Prometheus 监控", "x"),
    "q2": (900, 275, "慢查询里有缺索引的吗？", "q"),
    "n2": (640, 395, "先加索引、改 SQL", "x"),
    "q3": (1080, 395, "瓶颈在哪？", "q"),
    "l1": (175, 540, "读多热点 → 缓存", "a"),
    "l2": (475, 540, "附属的事 → 异步", "a"),
    "l3": (780, 540, "人多发布冲突 → 拆分", "a"),
    "l4": (1090, 540, "流量尖峰 → 限流", "a"),
}
edges = [("q1", "n1", "没有"), ("q1", "q2", "有"), ("q2", "n2", "有"), ("q2", "q3", "没有"),
         ("q3", "l1", ""), ("q3", "l2", ""), ("q3", "l3", ""), ("q3", "l4", "")]
s.tree(nodes, edges, ats=["有没有监控", "先接监控", "再查慢查询", "先加索引", "瓶颈在哪", "加缓存", "上消息队列",
                          "就拆服务", "做限流熔断"],
       order=["q1", "n1", "q2", "n2", "q3", "l1", "l2", "l3", "l4"], w=280, h=60, size=19)

# ---------------------------------------------------------------- 9. 工具点名
s = v.scene("这一步点名的工具", "以及刻意不用的")
s.say("这一步用到的工具：Spring Boot 或者 FastAPI 写应用，MySQL 存数据，Flyway 管理表结构的变更，"
      "ArchUnit 自动检查模块边界，Nginx 做负载均衡，Prometheus 加 Grafana 做监控。")
tools = [("🌱", "Spring Boot / FastAPI", "写单体应用", GREEN, "Spring Boot"),
         ("🐬", "MySQL", "唯一的数据库", BLUE, "MySQL 存数据"),
         ("🛫", "Flyway", "表结构变更有版本", TEAL, "Flyway"),
         ("🧱", "ArchUnit", "自动检查模块边界", PURPLE, "ArchUnit"),
         ("🚦", "Nginx", "两个实例 + 负载均衡", ORANGE, "Nginx"),
         ("📈", "Prometheus + Grafana", "第一天就上监控", AMBER, "Prometheus")]
for i, (ic, name, sub, col, at) in enumerate(tools):
    x = 240 + (i % 3) * 400
    y = 190 + (i // 3) * 120
    s.add(Card(x, y, 360, 96, name, sub=sub, icon=ic, color=col, size=22), at=at)
s.say("Redis、Kafka、Nacos，这一步刻意不用。最后把决定写成 ADR 零零一：写清楚代价，也写清楚什么信号出现时要重新评估。")
for i, name in enumerate(["Redis", "Kafka", "Nacos"]):
    s.add(Card(150 + i * 190, 470, 170, 70, name, color=RED, size=22), at=0.05 + i * 0.07)
    s.add(Mark(150 + i * 190 + 70, 440, ok=False, size=34), at=0.1 + i * 0.07)
s.add(Card(890, 490, 560, 150, "ADR-001 模块化单体 + MySQL", sub="代价：一起发布、回调同步慢、详情每次查库　信号：DB CPU > 70%、回调 P99 > 1 秒、团队 > 15 人",
           icon="📝", color=AMBER, size=22), at="ADR")

# ---------------------------------------------------------------- 10. 总结
s = v.scene("一句话总结")
s.say("一句话总结：第一天，一个模块化单体加一个数据库就够了。宏观上先简单，模块之间先砌好墙，然后盯住监控里的信号。")
s.add(Emoji(640, 230, "🍜", 120, float_amp=5), at=0.0)
s.add(Text(640, 360, "宏观上先简单，模块之间先砌好墙", 40, AMBER, bold=True), at="宏观上")
s.add(Text(640, 425, "盯住监控里的信号，再迈下一步", 32, GREEN), at="盯住")
s.say("下一节，用户多了，面馆的生意越来越好，我们给厨房请个帮手，再加一个备菜台，也就是 Redis。")
s.add(Card(640, 540, 520, 90, "下一节：6.2 加 Redis 缓存", sub="请帮手 + 备菜台", icon="🧑‍🍳", color=BLUE, size=26),
      at="下一节")

if __name__ == "__main__":
    v.main("../ch06-01-day-one-monolith.mp4")
