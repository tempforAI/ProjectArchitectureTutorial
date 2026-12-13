"""
第 2 章第 8 节视频：CQRS 与事件溯源，点菜和看账分开处理（约 4 分钟）

预览：python ch02_08_cqrs_event_sourcing.py --preview /tmp/p.png
生成：python ch02_08_cqrs_event_sourcing.py ../ch02-08-cqrs-event-sourcing.mp4
"""
from explainer import (AMBER, BLUE, GREEN, MUTED, ORANGE, PINK, PURPLE, RED, TEAL, Arrow, Bubble, Card, Code, Emoji,
                       Flow, Mark, Panel, Pulse, Text, Video)


def C(*a, **k):
    """卡片：副标题字号统一放大到 17，保证看得清"""
    k.setdefault("sub_size", 17)
    return Card(*a, **k)


def N(x, y, label, icon="", color=BLUE, w=170, h=150, sub="", size=24):
    """架构图节点（图标在上，名字在下）"""
    return Card(x, y, w, h, label, sub, icon, color, layout="col", size=size, sub_size=16)


v = Video("第 2 章 · 宏观架构", "2.8 CQRS 与事件溯源", accent=TEAL, accent2=AMBER)

# ---------------------------------------------------------------- 片头
v.cover("CQRS 与事件溯源", "点菜和看账分开处理",
        "这一节讲两个名字很唬人的东西：CQRS 和事件溯源。其实它们各自只说了一件很朴素的事。",
        ["🧾", "📒", "🔁", "⏪"])

# ---------------------------------------------------------------- 1. CQRS 比喻
s = v.scene("先打个比方：CQRS", "点菜窗口和经理办公室")
s.say("一家大餐厅每天有两类事。点菜，要的是准：还有没有料，这桌结没结账，不对就当场拒绝。")
s.add(Panel(330, 330, 520, 360, "后厨点菜窗口", BLUE), at="点菜")
s.add(N(330, 270, "点菜", "🧑‍🍳", BLUE, w=180, h=130), at="点菜")
s.add(C(330, 420, 380, 70, "要准：规则严格检查", icon="✅", color=BLUE, size=22), at="要的是准")
s.say("看账，是经理在办公室看报表：今天卖了多少，哪道菜最火。要的是快和方便。")
s.add(Panel(950, 330, 520, 360, "经理办公室", AMBER), at="看账")
s.add(N(950, 270, "看账", "📊", AMBER, w=180, h=130), at="看账")
s.add(C(950, 420, 380, 70, "要快：各种角度随便查", icon="⚡", color=AMBER, size=22), at="快和方便")
s.say("聪明的餐厅把两件事分开，每处理完一单，就抄一份到办公室。这就是 C Q R S，命令和查询分开，各用各的模型。")
a = s.add(Arrow((590, 330), (690, 330), color=GREEN, width=3), at="抄一份")
s.add(Flow(a, color=GREEN, count=2, speed=0.6), at="抄一份")
s.add(C(640, 575, 700, 70, "命令端改数据 · 查询端读数据 · 中间靠「抄一份」", icon="🔀", color=GREEN, size=22),
      at="各用各的模型")

# ---------------------------------------------------------------- 2. 事件溯源比喻
s = v.scene("再打个比方：事件溯源", "存折上的明细，而不是余额")
s.say("再看你的存折。银行最核心的数据，不是余额，而是每一笔交易。")
s.table(70, 150, [150, 130, 130, 140], ["摘要", "存入", "支出", "余额"], [
    ["工资", "8000", "", "8000"],
    ["房租", "", "2500", "5500"],
    ["买菜", "", "86", "5414"],
], ats=["每一笔", "每一笔", "每一笔"], row_h=62, size=22, highlight_col=3)
s.say("余额只是把交易从头加减一遍算出来的。存折只能往后打印，打错了也不能涂改，只能再记一笔冲正。")
s.add(C(330, 440, 500, 70, "余额 = 从头算一遍", icon="🧮", color=AMBER, size=24), at="算出来")
s.add(C(330, 530, 500, 70, "只追加，不涂改", icon="🚫", color=RED, size=24), at="不能涂改")
s.say("事件溯源就是这样记账：不存订单现在是什么状态，而是存下单、付款、发货这一个个事件，当前状态靠回放算出来。")
evs = [("OrderPlaced", "已下单", BLUE), ("OrderPaid", "已付款", TEAL), ("OrderShipped", "已发货", GREEN)]
for i, (e, cn, col) in enumerate(evs):
    s.add(C(960, 170 + i * 95, 400, 78, e, cn, "📌", col, size=23), at=["下单", "付款", "发货"][i])
s.add(Text(960, 450, "▼ 回放", 24, MUTED), at="回放")
st = s.add(C(960, 525, 400, 80, "当前状态：SHIPPED", icon="📦", color=AMBER, size=24), at="算出来。")
s.add(Pulse(st, color=AMBER, duration=2.0), at="算出来。")

# ---------------------------------------------------------------- 3. 痛点
s = v.scene("它解决什么问题", "一张订单表扛不住的压力")
s.say("先看最常见的写法，一张订单表，增删改查全对着它。下单要严格的事务，列表页要少关联，报表要全表汇总，搜索要模糊匹配。")
tb = s.add(N(380, 350, "orders 表", "🗄️", RED, w=200, h=150), at="一张订单表")
users = [("下单", "🛒", BLUE, 110, 210), ("列表页", "📋", TEAL, 110, 490), ("报表", "📊", AMBER, 650, 210),
         ("搜索", "🔍", PURPLE, 650, 490)]
for n, ic, col, x, y in users:
    c = s.add(C(x, y, 160, 70, n, icon=ic, color=col, size=22), at=n)
    s.add(Arrow(c, tb, color=col), at=n)
s.add(Text(380, 600, "四种需求挤在一个模型上，互相拖累", 22, RED), at="模糊匹配")
s.say("更要命的是，每次更新都把旧状态覆盖掉。客服问，这单到底是先付款还是先取消的？数据库里只剩一个 CANCELLED。")
row = s.add(C(1000, 230, 380, 80, "status = PLACED", icon="📝", color=BLUE, size=24), at="每次更新")
s.hide(row, at="覆盖")
row2 = s.add(C(1000, 230, 380, 80, "status = PAID", icon="📝", color=TEAL, size=24), at="覆盖")
s.hide(row2, at="客服问")
s.add(C(1000, 230, 380, 80, "status = CANCELLED", icon="📝", color=RED, size=24), at="客服问")
s.add(Bubble(1000, 380, "先付款还是先取消？不知道", w=440, color=RED, icon="❓", tail=None),
      at="只剩一个")
s.say("产品又问，用户下单后平均多久付款？历史没存下来，这个问题永远答不了。")
s.add(Bubble(1000, 520, "下单后多久付款？没法统计", w=440, color=AMBER, icon="⏱️", tail=None), at="多久付款")

# ---------------------------------------------------------------- 4. 架构
s = v.scene("合起来的样子", "写的一边存事件，读的一边做投影")
s.say("把两个想法合起来。命令进来，订单聚合根先读出历史事件，回放成当前状态，检查规则，再把新事件追加到事件存储。")
u = s.add(Emoji(70, 300, "🧑‍💻", 56), at="命令进来")
agg = s.add(N(260, 300, "订单聚合根", "🧠", BLUE, w=190, h=140, sub="回放 → 检查规则"), at="订单聚合根")
a1 = s.add(Arrow(u, agg, color=BLUE, label="命令"), at="命令进来")
es = s.add(N(560, 300, "事件存储", "📒", AMBER, w=190, h=140, sub="只追加"), at="事件存储")
a2 = s.add(Arrow(agg, es, color=AMBER, label="新事件"), at="追加")
s.add(Flow(a2, color=AMBER, count=2, speed=0.7), at="追加")
s.say("投影器在后台订阅这些事件，把它们翻译成两个读模型：订单列表和销售统计。")
pj = s.add(N(860, 300, "投影器", "🔁", PURPLE, w=180, h=140, sub="后台异步"), at="投影器")
a3 = s.add(Arrow(es, pj, color=PURPLE), at="订阅")
s.add(Flow(a3, color=PURPLE, count=2, speed=0.6), at="订阅")
r1 = s.add(C(1100, 240, 230, 80, "订单列表", "我的订单页", "📋", TEAL, size=22), at="订单列表")
r2 = s.add(C(1100, 370, 230, 80, "销售统计", "运营看板", "📊", GREEN, size=22), at="销售统计")
s.add(Arrow(pj, r1, color=TEAL), at="订单列表")
s.add(Arrow(pj, r2, color=GREEN), at="销售统计")
s.say("查询只读读模型，从不碰事件存储。读模型坏了也不怕，清空后从第一个事件重新回放就行。")
q = s.add(C(1100, 520, 230, 76, "查询端", "只读读模型", "🔍", TEAL, size=22), at="查询只读")
s.add(Arrow(q, r2, color=TEAL), at="查询只读")
rb = s.add(Arrow((560, 380), (860, 380), color=GREEN, dashed=True, curve=0.35), at="重新回放")
s.add(Text(710, 445, "重建：从第 1 个事件回放", 22, GREEN, bold=True), at="重新回放")

# ---------------------------------------------------------------- 5. Java 聚合根
s = v.scene("关键代码：聚合根", "Java · 决定和应用分开")
s.say("看 Java 的订单聚合根。它的方法分两类。决定，比如 pay，只检查规则，通过了就返回一个事件，自己不改状态。")
code = s.add(Code(60, 130, 780, 470, """// 决定：只检查规则，返回事件
public List<NewEvent> pay(long amount) {
    if (status != Status.PLACED)
        throw new ApiException(422, "只有 PLACED 能付款");
    if (amount != total)
        throw new ApiException(422, "金额不一致");
    return List.of(new NewEvent("OrderPaid",
                                Map.of("amount", amount)));
}

// 应用：只改状态，不做任何检查
public void apply(StoredEvent e) {
    switch (e.type()) {
        case "OrderPaid"    -> status = Status.PAID;
        case "OrderShipped" -> status = Status.SHIPPED;
    }
}""", "java", "Order.java", size=18, type_speed=70), at="Java")
s.focus(code, [3, 4, 5, 6, 7, 8], at="只检查规则")
s.add(C(1060, 230, 360, 90, "决定", "规则在这里，可以拒绝", "⚖️", BLUE, size=24), at="决定")
s.say("应用，只把已经发生的事件套到自己身上，不做任何检查。因为事件是历史事实，今天的规则管不了昨天的事。")
s.focus(code, [12, 13, 14, 15], at="不做任何检查")
s.add(C(1060, 380, 360, 90, "应用", "回放历史时用，从不拒绝", "📥", AMBER, size=24), at="应用")
s.add(Bubble(1060, 530, "规则只管未来，不管历史", w=360, color=GREEN, icon="💡", tail=None), at="昨天的事")

# ---------------------------------------------------------------- 6. Python 四步 + 并发
s = v.scene("关键代码：处理命令的四步", "Python · 乐观并发")
s.say("再看 Python。每个命令都是同样的四步：读历史，回放，决定，带着版本号追加。")
pc = s.add(Code(60, 130, 720, 300, """def _handle(order_id, expected_version, decide):
    history = store.load(order_id)          # 1 读历史
    order = Order.replay(order_id, history) # 2 回放
    expected = expected_version or order.version
    events = decide(order)                  # 3 决定
    return store.append(order_id,           # 4 追加
                        expected, events)""", "python", "cqrs-es/python/app/main.py", size=18, type_speed=70),
            at="Python")
s.focus(pc, [6, 7], at="版本号")
s.say("版本号是防止冲突的关键。客服打开订单时是第一版，准备取消；这时用户付了款，订单变成第二版。客服再提交取消，就会被拒绝。")
s.add(C(330, 500, 280, 70, "用户付款 · 基于 v1", icon="💳", color=GREEN, size=20), at="用户付了款")
s.add(Mark(520, 500, ok=True, size=40), at="第二版")
s.add(C(330, 585, 280, 60, "客服取消 · 基于 v1", icon="🎧", color=RED, size=20), at="客服再提交")
s.add(Text(560, 585, "409", 30, RED, bold=True), at="拒绝")
s.add(C(1030, 300, 400, 110, "乐观并发", "不加锁，写时核对版本，对不上就拒绝", "🔢", AMBER, size=24), at="版本号是")
s.say("这比后来的覆盖先来的要安全得多。真实项目里，用数据库的唯一约束就能实现。")
s.add(C(1030, 470, 400, 90, "UNIQUE(stream_id, version)", "两人同写第 2 版，后到的插不进去", "🗄️", TEAL,
        size=20), at="唯一约束")

# ---------------------------------------------------------------- 7. 演示
s = v.scene("跑一跑看效果", "最终一致、时光机、重建")
s.say("跑一下示例代码。先故意把投影调慢，下单成功后马上查读模型，返回四百零四，读模型落后了一个事件。两秒后再查，就有了。这就是最终一致。")
s.add(C(230, 200, 330, 76, "下单成功 · 事件 1 个", icon="✅", color=GREEN, size=21), at="下单成功")
s.add(C(230, 300, 330, 76, "马上查：404，落后 1 个", icon="⏳", color=RED, size=21), at="四百零四")
s.add(C(230, 400, 330, 76, "两秒后：查到了", icon="👀", color=TEAL, size=21), at="两秒后")
s.say("再看订单的完整历史，三个事件。时光机只回放第一个事件，看到的就是刚下单时的样子。")
for i, (e, col) in enumerate([("v1 OrderPlaced", BLUE), ("v2 OrderPaid", TEAL), ("v3 OrderShipped", GREEN)]):
    s.add(C(700, 200 + i * 90, 280, 70, e, color=col, size=21), at="三个事件")
s.add(Bubble(1060, 200, "回到 v1：PLACED", w=280, color=BLUE, icon="⏪", tail="left"), at="时光机")
s.say("最后清空读模型，从第一个事件重新回放，九个事件不到一毫秒，统计结果和之前一模一样。")
s.add(C(850, 520, 560, 90, "重建：回放 9 个事件", "重建前后完全一致：True", "🔁", PURPLE, size=24), at="重新回放")

# ---------------------------------------------------------------- 8. 新麻烦
s = v.scene("新麻烦和对策", "最终一致、改结构、删数据")
s.say("事件溯源也带来新麻烦。第一，写完马上读不到。对策是命令直接返回最新状态，或者前端先乐观更新。")
s.bullets(80, 170, [("⏳", "写完读不到 → 命令直接返回结果，前端乐观更新")],
          ats=["写完马上读不到"], size=23, max_w=1100, gap=82)
s.say("第二，事件结构要改，旧事件不能动，就加可选字段，或者写升级器。第三，用户要删除个人信息，就别把个人信息写进事件。"
      "第四，回放太慢就存快照。最后，投影里千万别发短信，不然一重建，所有人都会收到两年前的短信。")
s.bullets(80, 252, [("🧬", "事件要改结构 → 加可选字段，或写升级器，绝不改旧事件"),
                    ("🗑️", "要删个人数据 → 个人信息不进事件，或用加密粉碎"),
                    ("🐢", "回放越来越慢 → 每 N 个事件存一份快照"),
                    ("📵", "重建时别重复做事 → 投影只改数据，不发短信")],
          ats=["结构要改", "删除", "快照", "发短信"], size=23, max_w=1100, gap=82)

# ---------------------------------------------------------------- 9. 对比
s = v.scene("怎么选：三种方案对比", "普通 CRUD、只用 CQRS、CQRS 加事件溯源")
s.say("把三种方案放在一起比。普通增删改查最简单，大多数模块用它就够。只用 C Q R S，读模型可以放到搜索引擎里，代价是最终一致。"
      "再加上事件溯源，你得到完整历史和随时重建的能力，代价是复杂度最高。")
s.table(70, 140, [230, 300, 300, 310], ["", "普通 CRUD", "只用 CQRS", "CQRS + 事件溯源"], [
    ["复杂度", "低 ✅", "中", "高 ⚠️"],
    ["读写各自优化", "❌", "✅", "✅"],
    ["完整历史 / 时光机", "❌", "❌", "✅"],
    ["从历史算新报表", "❌", "❌", "✅"],
    ["一致性", "强一致", "最终一致", "最终一致"],
    ["典型场景", "后台管理、配置", "订单搜索、看板", "订单、支付、积分"],
], ats=["最简单", "搜索引擎", "完整历史", "随时重建", "最终一致", "复杂度最高"], row_h=62, size=21)

# ---------------------------------------------------------------- 10. 什么时候选
s = v.scene("什么时候用", "只用在最需要它的模块")
s.say("先问，这个模块的读和写差别大吗？不大，就老老实实增删改查。差别大，再问需不需要完整历史。不需要，只用 C Q R S。"
      "需要的话，还要看团队能不能接受最终一致和更高的复杂度，能，才上事件溯源。")
s.tree({
    "q1": (640, 160, "读写需求差别大？", "q"),
    "a1": (330, 290, "普通 CRUD", "x"),
    "q2": (900, 290, "需要完整历史 / 审计？", "q"),
    "a2": (640, 420, "只用 CQRS", "a"),
    "q3": (1030, 420, "团队能接受复杂度？", "q"),
    "a3": (850, 560, "CRUD + 审计日志", "x"),
    "a4": (1110, 560, "CQRS + 事件溯源", "a"),
}, [("q1", "a1", "否"), ("q1", "q2", "是"), ("q2", "a2", "否"), ("q2", "q3", "是"), ("q3", "a3", "否"),
    ("q3", "a4", "能")],
    ats=["差别大吗", "增删改查", "完整历史", "只用 C Q R S", "复杂度", "接受最终一致", "上事件溯源"],
    w=240, h=58, size=19)
s.add(C(250, 500, 340, 120, "订单、支付、积分账户", "适合事件溯源；商品后台、配置用 CRUD", "🎯", PURPLE, size=22),
      at="上事件溯源")

# ---------------------------------------------------------------- 11. 工具
s = v.scene("工具点名", "别从零造轮子")
s.say("工具方面，Java 首选 Axon 框架，聚合、事件处理、快照、升级器一整套都有。专业的事件存储用 Event Store DB。"
      "规模不大，就用 Postgres 建一张带唯一约束的事件表。")
tools = [("Axon Framework", "Java 的 CQRS 加事件溯源全家桶", "🧩", BLUE, "Axon"),
         ("EventStoreDB / KurrentDB", "专门的事件存储数据库", "📒", AMBER, "Event Store DB"),
         ("PostgreSQL 事件表", "(stream_id, version) 唯一约束", "🐘", TEAL, "Postgres")]
for i, (t, sub, ic, col, at) in enumerate(tools):
    s.add(C(330, 190 + i * 110, 500, 90, t, sub, ic, col, size=23), at=at)
s.say("读模型放到 Elasticsearch、Redis 或者 ClickHouse 里。Kafka 适合把事件传给别的服务，但不适合当事件存储。")
reads = [("Elasticsearch", "搜索", "🔍", PURPLE, "Elasticsearch"), ("Redis", "快速查询", "⚡", RED, "Redis"),
         ("ClickHouse", "报表分析", "📊", GREEN, "ClickHouse")]
for i, (t, sub, ic, col, at) in enumerate(reads):
    s.add(C(950, 190 + i * 100, 420, 80, t, sub, ic, col, size=22), at=at)
s.add(C(950, 520, 420, 80, "Kafka：传事件 ✅ 当存储 ❌", icon="📨", color=ORANGE, size=21), at="不适合")

# ---------------------------------------------------------------- 12. 总结
s = v.scene("一句话总结")
s.say("C Q R S 是点菜和看账分开，各用各的模型。事件溯源是只记流水，状态靠算。")
s.add(C(380, 250, 470, 110, "CQRS", "点菜和看账分开，各用各的模型", "🔀", TEAL, size=26), at="点菜和看账")
s.add(C(900, 250, 470, 110, "事件溯源", "只记流水，状态靠算", "📒", AMBER, size=26), at="只记流水")
s.say("一个负责查得快，一个负责记得全。但记住，它们只适合系统里最需要的那一两个模块，大部分地方，增删改查就够了。")
s.add(C(640, 440, 760, 90, "只用在最需要的模块，其余继续 CRUD", icon="🎯", color=GREEN, size=26), at="最需要")

if __name__ == "__main__":
    v.main("../ch02-08-cqrs-event-sourcing.mp4")
