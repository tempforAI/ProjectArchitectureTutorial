"""
第 2 章第 1 节视频：单体架构，小饭馆的厨房

预览：python ch02_01_monolith.py --preview /tmp/p.png
生成：python ch02_01_monolith.py ../ch02-01-monolith.mp4
"""
from explainer import (AMBER, BLUE, GREEN, MUTED, ORANGE, PINK, PURPLE, RED, TEAL, Arrow, Bars, Bubble, Card, Code,
                       Counter, Emoji, Flow, Mark, Node, Panel, Pulse, Text, Video)

v = Video("第 2 章 · 宏观架构", "2.1 单体架构", accent=AMBER, accent2=BLUE)

# ---------------------------------------------------------------- 片头
v.cover("单体架构", "小饭馆的厨房：一个进程、一个部署包、一个数据库",
        "第二章第一节，单体架构。我们从一家小面馆说起，看看为什么绝大多数项目，都应该从单体开始。",
        ["🍜", "👨‍🍳", "📦", "🗄️"])

# ---------------------------------------------------------------- 1. 比喻
s = v.scene("先打个比方", "街角的小面馆")
s.say("街角有一家小面馆，只有一个厨房，老板一个人从下面、浇头到收钱全包了。")
guest = s.add(Node(170, 300, "客人", "🧑", BLUE, w=160, h=140), at="街角")
boss = s.add(Node(500, 300, "老板兼厨师", "👨‍🍳", AMBER, w=200, h=150), at="老板")
ar1 = s.add(Arrow(guest, boss, label="点一碗面"), at="一个厨房")
s.add(Flow(ar1, icon="🍜", count=2, speed=0.45, size=8), at="全包了")
kitchen = s.add(Panel(900, 300, 420, 300, "一个厨房", AMBER, dashed=True), at="一个厨房")
s.add(Card(800, 240, 170, 80, "灶台", icon="🔥", color=ORANGE, size=22), at="下面")
s.add(Card(1000, 240, 170, 80, "冰箱", icon="🧊", color=TEAL, size=22), at="浇头")
s.add(Card(800, 360, 170, 80, "案板", icon="🔪", color=PURPLE, size=22), at="收钱")
s.add(Card(1000, 360, 170, 80, "钱箱", icon="💰", color=GREEN, size=22), at="收钱")
s.say("它效率很高，因为根本不需要沟通，整个流程就在老板脑子里。想加一道新菜，第二天就能上。")
s.add(Bubble(640, 530, "不用沟通，第二天就能上新菜", w=420, color=GREEN, icon="⚡"), at="效率很高")
s.say("单体架构，就是这家小面馆的厨房：一个程序，一个进程，一个数据库，什么都在里面。")
s.add(Pulse(kitchen, AMBER, duration=3.5), at="单体架构")

# ---------------------------------------------------------------- 2. 三个一
s = v.scene("单体到底是什么", "记住三个「一」")
s.say("先给一个准确的定义。单体，就是整个系统作为一个整体来打包、部署和运行。")
user = s.add(Node(130, 330, "用户", "🧑‍💻", BLUE, w=150, h=130), at="准确的定义")
app = s.add(Panel(560, 300, 560, 330, "一个进程：shop.jar", AMBER), at="一个整体")
mods = [("商品", "🏷️", BLUE, 400, 220), ("下单", "🛒", AMBER, 560, 220), ("库存", "📦", TEAL, 720, 220),
        ("短信", "💬", PINK, 400, 360), ("报表", "📊", PURPLE, 560, 360), ("用户", "👤", GREEN, 720, 360)]
for name, ic, c, x, y in mods:
    s.add(Card(x, y, 140, 100, name, icon=ic, color=c, layout="col", size=21), at="打包")
ar = s.add(Arrow(user, app, label="HTTP"), at="部署")
s.add(Flow(ar, count=2, speed=0.6), at="运行")
s.say("记住三个一：一个部署包，一个进程，一个数据库。模块之间互相调用，就是普通的函数调用。")
db = s.add(Node(1080, 300, "一个数据库", "🗄️", TEAL, w=180, h=150, sub="商品·库存·订单表"), at="一个数据库")
ar2 = s.add(Arrow(app, db, label="SQL"), at="一个数据库")
s.add(Flow(ar2, color=TEAL, count=2, speed=0.5), at="函数调用")
s.add(Text(560, 515, "模块之间 = 函数调用，几纳秒，不走网络", 22, AMBER), at="普通的函数调用")
s.say("注意，部署三份一模一样的程序，它还是单体。判断标准是，能不能只部署其中一部分功能。")
s.add(Bubble(1060, 520, "部署 3 份，还是单体", w=300, color=AMBER, icon="💡"), at="部署三份")

# ---------------------------------------------------------------- 3. 单体不等于大泥球
s = v.scene("单体不等于大泥球", "两个维度，别搞混")
s.say("很多人一听单体，就想到几十万行代码搅成一团。那种状态有个名字，叫大泥球。")
s.add(Emoji(1080, 250, "🌀", 110, float_amp=5), at="搅成一团")
s.add(Text(1080, 345, "大泥球", 26, RED, bold=True), at="大泥球")
s.say("可是单体说的是部署方式，大泥球说的是代码组织，这是两件独立的事。")
s.table(70, 160, [230, 330, 300], ["", "代码组织得好", "代码组织得乱"],
        [["一个整体部署", "分层单体、模块化单体", "大泥球单体"],
         ["拆成多个服务", "设计良好的微服务", "分布式大泥球"]],
        ats=["部署方式", "代码组织"], row_h=78, size=22)
s.say("最惨的是把大泥球直接拆成微服务，原来的乱一点没少，还多了网络超时和数据不一致。")
s.add(Card(845, 470, 340, 80, "又乱又要走网络", icon="💥", color=RED, size=22), at="最惨")
s.add(Mark(1080, 470, ok=False, size=60), at="数据不一致")

# ---------------------------------------------------------------- 4. 代码
s = v.scene("完整例子：单体下单", "一个函数，从上往下写完")
s.say("我们用单体来做电商下单。校验商品，扣库存，满三百减三十，保存订单，最后发短信。")
steps = [("校验商品", "🏷️"), ("扣减库存", "📦"), ("满 300 减 30", "🧮"), ("保存订单", "🧾"), ("发短信", "💬")]
for i, (t, ic) in enumerate(steps):
    s.add(Card(170, 175 + i * 88, 240, 70, t, icon=ic, color=[BLUE, TEAL, AMBER, GREEN, PINK][i], size=21),
          at=["校验商品", "扣库存", "满三百", "保存订单", "发短信"][i])
code = Code(330, 130, 910, 480, """@PostMapping("/orders")
public Order placeOrder(@RequestBody PlaceOrderRequest req) {
    return db.inTransaction(() -> {          // 一个事务包住全部
        for (ItemRequest item : req.items()) {
            Product p = db.products.get(item.productId());
            int left = db.stock.get(p.id());
            if (left < item.quantity()) throw new ApiException("库存不足");
            db.stock.put(p.id(), left - item.quantity());
            amount += p.price() * item.quantity();
        }
        int discount = amount >= 300 ? 30 : 0;
        Order o = saveOrder(req.userId(), lines, amount - discount);
        sendSms(req.userId(), "订单已创建");   // 普通方法调用
        return o;
    });
}""", lang="java", title="ShopController.java", size=17, type_speed=90)
s.say("看Java代码，整个流程就是一个函数。第三行，一个数据库事务把所有步骤包在一起。")
s.add(code, at="看Java代码")
s.focus(code, [3], at="第三行")
s.say("库存不够就抛异常，前面扣掉的库存自动回滚。在微服务里，同样的事要用分布式事务，复杂得多。")
s.focus(code, [7, 8], at="库存不够")
s.say("最后一行发短信，也只是一个普通的方法调用。简单、快，出了错打一个断点就能从头跟到尾。")
s.focus(code, [13], at="发短信")

# ---------------------------------------------------------------- 5. 好处
s = v.scene("单体的好处", "为什么大多数项目从它开始")
s.say("单体的好处，可以总结成五个字：快、简单、便宜。")
s.bullets(80, 180, [("⚡", "开发快：建个项目就能写业务"), ("🔗", "调用快：函数调用，不走网络"),
                    ("🧾", "事务简单：一个数据库事务"), ("🐞", "调试简单：一个进程、一份日志"),
                    ("💰", "成本低：一两台机器就能跑")],
          ats=["好处", "五个字", "快、", "简单", "便宜"], size=24, gap=78, max_w=520)
s.say("我们跑一下范例，一次下单只要两毫秒。函数调用是纳秒级的，网络调用是毫秒级的，差了上千倍。")
s.add(Card(950, 220, 360, 110, "一次下单", icon="🛒", color=GREEN, size=24), at="跑一下")
s.add(Counter(950, 330, 0, 2, "{:.0f} ms", size=56, color=GREEN), at="两毫秒")
s.add(Card(800, 450, 260, 80, "函数调用", sub="约几纳秒", icon="🔗", color=GREEN, size=22), at="纳秒级")
s.add(Card(1090, 450, 260, 80, "网络调用", sub="几毫秒起步", icon="🌐", color=RED, size=22), at="毫秒级")
s.say("像Stack Overflow和Shopify这样的大网站，核心系统都是单体，撑住了巨大的流量。")
s.add(Bubble(990, 580, "单体能撑很大的规模", w=320, color=AMBER, icon="🌍"), at="Stack Overflow")

# ---------------------------------------------------------------- 6. 代价一：故障传染
s = v.scene("代价一：故障传染", "冰箱坏了，全店停摆")
s.say("单体的代价，也来自它什么都在一起。我们在范例里打开短信故障的开关，再下一次单。")
p = s.add(Panel(540, 330, 620, 360, "一个进程，一个事务", AMBER), at="什么都在一起")
o = s.add(Card(360, 250, 190, 90, "下单", icon="🛒", color=AMBER, size=24), at="什么都在一起")
st = s.add(Card(720, 250, 190, 90, "库存", icon="📦", color=TEAL, size=24), at="什么都在一起")
sms = s.add(Card(360, 440, 190, 90, "短信", icon="💬", color=PINK, size=24), at="短信故障")
a1 = s.add(Arrow(o, st, label="扣库存"), at="再下一次单")
a2 = s.add(Arrow(o, sms, label="发短信"), at="再下一次单")
s.add(Flow(a2, color=RED, count=1, speed=0.5), at="再下一次单")
s.say("短信服务一挂，异常一路抛上来，整个事务回滚，用户连单都下不了。")
s.add(Mark(500, 440, ok=False, size=56), at="短信服务一挂")
s.add(Pulse(o, RED, duration=3), at="整个事务回滚")
s.add(Text(1050, 250, "HTTP 503", 34, RED, bold=True), at="下不了")
s.add(Text(1050, 300, "下单失败，库存已回滚", 22, MUTED), at="下不了")
s.say("一个不那么重要的功能，拖垮了最重要的下单。这就像冰箱坏了，连面都没法煮。")
s.add(Emoji(1050, 420, "🧊", 80, float_amp=4), at="冰箱坏了")
s.add(Text(1050, 500, "冰箱坏了 = 全店停摆", 22, AMBER), at="没法煮")

# ---------------------------------------------------------------- 7. 代价二：资源争抢
s = v.scene("代价二：资源争抢", "炖汤占着灶，大家都得等")
s.say("第二个代价是资源争抢。运营同学点开销售报表，一条很重的统计SQL占着数据库两秒钟。")
s.add(Node(200, 260, "报表", "📊", PURPLE, w=170, h=130), at="销售报表")
dbn = s.add(Node(640, 260, "共用的数据库", "🗄️", TEAL, w=220, h=140), at="统计")
s.add(Node(1080, 260, "下单", "🛒", AMBER, w=170, h=130), at="资源争抢")
ra = s.add(Arrow((290, 260), dbn, label="锁住 2 秒", color=PURPLE), at="占着数据库")
s.add(Flow(ra, color=PURPLE, count=3, speed=0.8), at="两秒钟")
s.add(Arrow((990, 260), dbn, label="排队等…", color=AMBER, dashed=True), at="两秒钟")
s.say("这时候下单就只能排队。平时两毫秒，报表运行时变成了一千八百毫秒。")
s.add(Bars(250, 440, [("平时下单", 2, GREEN), ("报表期间下单", 1812, RED)], length=560, label_w=220, size=22,
           unit=" ms", bar_h=40, gap=72), at="平时两毫秒")
s.say("这两个问题在规模小的时候，都有便宜的解法：短信挪到事务之后异步发，报表去查只读从库。")
s.add(Card(1060, 440, 300, 64, "短信 → 异步", icon="📨", color=GREEN, size=21), at="异步发")
s.add(Card(1060, 530, 300, 64, "报表 → 只读从库", icon="📖", color=GREEN, size=21), at="只读从库")

# ---------------------------------------------------------------- 8. 怎么扩
s = v.scene("单体也能扛大流量", "多部署几份就行")
s.say("很多人以为流量大了就必须拆微服务。其实单体也能水平扩展，多部署几份就行。")
u = s.add(Node(110, 330, "用户", "👥", BLUE, w=140, h=120), at="流量大了")
lb = s.add(Node(330, 330, "Nginx", "🚦", GREEN, w=150, h=120, sub="负载均衡"), at="水平扩展")
reps = []
for i in range(3):
    reps.append(s.add(Card(620, 190 + i * 140, 220, 90, "shop.jar", sub=f"副本 {i + 1}", icon="📦", color=AMBER, size=21),
                      at="多部署几份"))
au = s.add(Arrow(u, lb), at="水平扩展")
s.add(Flow(au, count=3, speed=0.7), at="多部署几份")
for r in reps:
    ar_ = s.add(Arrow(lb, r), at="多部署几份")
    s.add(Flow(ar_, count=1, speed=0.6), at="多部署几份")
s.say("前提是应用无状态，登录信息放进Redis，数据放进MySQL，再加上缓存和读写分离，几千QPS很常见。")
rd = s.add(Node(1000, 230, "Redis", "⚡", RED, w=170, h=120, sub="登录状态·缓存"), at="Redis")
my = s.add(Node(1000, 430, "MySQL", "🗄️", TEAL, w=170, h=120, sub="主从·读写分离"), at="MySQL")
for r in reps:
    s.add(Arrow(r, rd, color=RED), at="Redis")
    s.add(Arrow(r, my, color=TEAL), at="MySQL")
s.say("单体真正的瓶颈通常不是流量，而是人：几十个开发者挤在一个代码库里一起发布。")
s.add(Bubble(330, 520, "瓶颈是「人」，不是「量」", w=360, color=AMBER, icon="👥"), at="而是人")

# ---------------------------------------------------------------- 9. 对比表
s = v.scene("和相邻架构比一比", "单体、模块化单体、微服务")
s.say("把单体和它的两个邻居放在一起比一比。")
s.table(80, 140, [260, 290, 290, 290], ["", "单体", "模块化单体", "微服务"],
        [["部署单元", "1 个", "1 个", "很多个"],
         ["初期开发速度", "✅", "✅", "❌"],
         ["多团队协作", "❌", "⚠️", "✅"],
         ["独立扩容", "❌", "❌", "✅"],
         ["将来好不好拆", "难", "容易", "已经拆了"],
         ["运维成本", "低", "低", "高"]],
        ats=["单体和", "两个邻居", "比一比", None, None, None], highlight_col=1, row_h=64, size=22)
s.say("单体开发最快、成本最低。它的短板是多团队协作和独立扩容，而模块化单体能补上将来好拆这一项。")

# ---------------------------------------------------------------- 10. 决策树
s = v.scene("什么时候选单体", "先问人，再问量")
s.say("怎么判断？先问人：是不是有三个以上的小组，经常互相等着发布？")
s.tree({"q1": (640, 170, "3 个以上小组互等发布?", "q"),
        "m": (300, 300, "考虑拆微服务", "x"),
        "q2": (900, 300, "某部分流量 10 倍以上?", "q"),
        "p": (640, 440, "单体 + 拆出热点", "a"),
        "q3": (1000, 440, "业务会继续变大?", "q"),
        "mm": (860, 570, "模块化单体", "a"),
        "s": (1120, 570, "单体 + 分层", "a")},
       [("q1", "m", "是"), ("q1", "q2", "否"), ("q2", "p", "是"), ("q2", "q3", "否"), ("q3", "mm", "是"),
        ("q3", "s", "否")],
       order=["q1", "m", "q2", "p", "q3", "mm", "s"],
       ats=["先问人", "互相等着", None, None, None, None, None], w=240, h=60, size=19)
s.say("不是的话再问量：有没有哪一块流量是别人的十倍？有就只把它拆出去。最后问业务会不会继续变大。")
s.say("一句话，拿不准的时候选单体。它是最容易后悔的选择，将来要拆也来得及。")

# ---------------------------------------------------------------- 11. 工具 + 总结
s = v.scene("相关工具", "做单体用到的东西很少")
s.say("做单体，用到的工具很少：Java用Spring Boot，Python用FastAPI或者Django。")
tools = [("Spring Boot", "☕", GREEN, "Java 单体事实标准"), ("FastAPI", "🐍", TEAL, "Python 轻量 Web"),
         ("Django", "🎸", BLUE, "自带后台的单体框架"), ("Nginx", "🚦", GREEN, "多副本负载均衡"),
         ("MySQL", "🗄️", TEAL, "一个库放所有数据"), ("Redis", "⚡", RED, "缓存与登录状态")]
ats = ["Spring Boot", "FastAPI", "Django", "Nginx", "MySQL", "Redis"]
for i, (n, ic, c, sub) in enumerate(tools):
    if i == 3:
        s.say("扩容的时候再加上Nginx、MySQL主从和Redis。")
    x = 230 + (i % 3) * 410
    y = 220 + (i // 3) * 150
    s.add(Card(x, y, 360, 110, n, sub=sub, icon=ic, color=c, size=24), at=ats[i])
s.say("记住这一节的结论：单体说的是部署方式，不是代码乱。先简单，守住边界，等人多了再拆。")
s.add(Card(640, 540, 900, 80, "先简单 · 守住边界 · 人多了再拆", icon="🎯", color=AMBER, size=26), at="先简单")

if __name__ == "__main__":
    v.main("../ch02-01-monolith.mp4")
