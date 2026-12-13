"""
第 2 章第 3 节视频：模块化单体，一个厨房里分出独立的灶台

预览：python ch02_03_modular_monolith.py --preview /tmp/p.png
生成：python ch02_03_modular_monolith.py ../ch02-03-modular-monolith.mp4
"""
from explainer import (AMBER, BLUE, GREEN, ORANGE, PINK, PURPLE, RED, TEAL, Arrow, Bubble, Card, Code, Emoji, Flow,
                       Mark, Node, Panel, Pulse, Text, Video)

v = Video("第 2 章 · 宏观架构", "2.3 模块化单体", accent=AMBER, accent2=TEAL)

# ---------------------------------------------------------------- 片头
v.cover("模块化单体", "一个厨房里分出独立的灶台",
        "第二章第三节，模块化单体。还是一个厨房，但我们给每类菜分出独立的灶台。",
        ["🍳", "🥟", "🥗", "📣"])

# ---------------------------------------------------------------- 1. 比喻
s = v.scene("先打个比方", "一个厨房，几个灶台")
s.say("菜单从二十道涨到两百道，十几个厨师挤在一个后厨，拿错调料，天天出乱子。")
kitchen = s.add(Panel(640, 380, 1120, 420, "一个厨房（一个进程）", AMBER, dashed=True), at="一个后厨")
swirl = s.add(Emoji(640, 380, "🌀", 72, float_amp=4), at="天天出乱子")
s.say("老板没有再租店面，而是在厨房里划出几个独立的灶台：热菜台、面点台、凉菜台，各有各的冰箱。")
s.hide(swirl, at="独立的灶台")
hot = s.add(Node(250, 330, "热菜台", "🍳", ORANGE, w=220, h=150, sub="自己的冰箱"), at="热菜台")
dough = s.add(Node(640, 330, "面点台", "🥟", AMBER, w=220, h=150, sub="自己的冰箱"), at="面点台")
cold = s.add(Node(1030, 330, "凉菜台", "🥗", GREEN, w=220, h=150, sub="自己的冰箱"), at="凉菜台")
s.say("热菜台要面点，只能从窗口递单子。出了一道菜，就喊一嗓子，谁关心谁去接。")
w = s.add(Arrow(hot, dough, label="窗口递单"), at="窗口递单子")
s.add(Flow(w, icon="📝", count=1, speed=0.5, size=8), at="窗口递单子")
s.add(Bubble(640, 470, "3 号桌的菜齐了！", w=330, color=TEAL, icon="📣"), at="喊一嗓子")
s.say("这就是模块化单体：部署上还是一个单体，代码按业务切成边界清楚的模块。")
s.add(Card(640, 548, 820, 56, "一次部署 · 按业务分模块 · 只走公开接口", icon="🎯", color=AMBER, size=22),
      at="模块化单体")

# ---------------------------------------------------------------- 2. 痛点
s = v.scene("痛点：分层单体长大以后", "层次清楚，业务一团乱")
s.say("上一节的分层单体做了一年，Service包里有四十多个类，彼此随便调用。")
pos = {"订单服务": (250, 260), "用户服务": (560, 200), "优惠券服务": (560, 420), "库存服务": (250, 480)}
nodes = {}
for i, (n, (x, y)) in enumerate(pos.items()):
    nodes[n] = s.add(Card(x, y, 220, 70, n, color=[AMBER, BLUE, PURPLE, TEAL][i], size=21), at="四十多个类")
s.say("订单服务直接改库存表，用户服务又反过来调订单服务，循环依赖只好加个Lazy糊过去。")
s.add(Arrow(nodes["订单服务"], nodes["库存服务"], color=RED, label="直接改库存表"), at="直接改库存表")
s.add(Arrow(nodes["用户服务"], nodes["订单服务"], color=RED), at="反过来调")
s.add(Arrow(nodes["优惠券服务"], nodes["用户服务"], color=RED), at="循环依赖")
s.add(Arrow(nodes["订单服务"], nodes["优惠券服务"], color=RED, curve=0.3), at="循环依赖")
s.say("老板说库存要单独拆出去，一查，库存表被二十三个地方直接关联。这不是部署的问题，是代码没有业务边界。")
s.bullets(780, 200, [("🔍", "改库存：要翻十几个类"), ("🔁", "循环依赖：@Lazy 糊过去"), ("🚫", "想拆库存：23 处直接 JOIN")],
          ats=["老板说", "一查", "二十三个地方"], size=21, gap=80, max_w=440)
s.add(Bubble(1000, 520, "缺的是业务边界", w=300, color=GREEN, icon="✂️"), at="没有业务边界")

# ---------------------------------------------------------------- 3. 模块长什么样
s = v.scene("模块长什么样", "公开接口 · 内部实现 · 自己的表")
s.say("我们把下单按业务切成四个模块：商品目录、库存、订单、通知，仍然跑在同一个进程里。")
s.add(Panel(640, 390, 1180, 440, "一个进程 · 一个数据库", TEAL, dashed=True), at="同一个进程")
mods = [("catalog 商品", BLUE, "CatalogApi"), ("inventory 库存", TEAL, "InventoryApi"),
        ("order 订单", AMBER, "OrderPlaced 事件"), ("notification 通知", PURPLE, "（不公开）")]
for i, (n, col, api) in enumerate(mods):
    s.add(Panel(200 + i * 293, 390, 260, 380, n, col), at=["商品目录", "库存", "订单", "通知"][i])
s.say("每个模块有三样东西：给别人用的公开接口，别人看不见的内部实现，还有只属于自己的表。")
for i, (n, col, api) in enumerate(mods):
    x = 200 + i * 293
    s.add(Card(x, 280, 220, 64, api, icon="🔓", color=GREEN, size=18), at="公开接口")
    s.add(Card(x, 380, 220, 64, "internal", icon="🔒", color=col, size=19), at="内部实现")
    s.add(Card(x, 480, 220, 64, ["catalog_*", "inventory_*", "orders_*", "notification_*"][i], icon="🗄️", color=col,
               size=18), at="自己的表")

# ---------------------------------------------------------------- 4. 调用还是事件
s = v.scene("调用还是事件", "需要结果就调用，只是通知就广播")
s.say("模块之间怎么说话？下单要查商品价格、要扣库存，需要结果，对方失败我也要失败，所以直接调用公开接口。")
o = s.add(Node(300, 360, "订单", "🧾", AMBER, w=200, h=140), at="下单")
c = s.add(Node(700, 200, "商品目录", "🏷️", BLUE, w=200, h=120), at="查商品价格")
i = s.add(Node(700, 380, "库存", "📦", TEAL, w=200, h=120), at="扣库存")
s.add(Arrow(o, c, label="CatalogApi"), at="直接调用")
s.add(Arrow(o, i, label="InventoryApi"), at="直接调用")
s.say("下单成功后发短信，不需要结果，短信晚几秒也没关系，就发布一个订单已创建的事件，谁关心谁订阅。")
n = s.add(Node(700, 560, "通知", "📱", PURPLE, w=200, h=120), at="发短信")
e = s.add(Arrow(o, n, color=PURPLE, dashed=True, label="OrderPlaced"), at="发布")
s.add(Flow(e, icon="📣", count=1, speed=0.45, size=8), at="谁关心谁订阅")
s.say("以后要加积分、通知仓库，订单模块一行都不用改，只是多了几个订阅者。")
s.add(Card(1080, 470, 240, 64, "积分", icon="⭐", color=GREEN, size=21), at="加积分")
s.add(Card(1080, 570, 240, 64, "仓库", icon="🚚", color=ORANGE, size=21), at="通知仓库")
s.add(Text(1080, 380, "订单一行不改", 24, GREEN, bold=True), at="一行都不用改")

# ---------------------------------------------------------------- 5. 代码
s = v.scene("订单模块的代码", "OrderManagement.java")
code = Code(60, 130, 820, 470, """@Transactional   // 一个本地事务：扣库存 + 写订单 + 登记事件
public Map<String, Object> placeOrder(String userId, List<Item> items) {
    for (Item item : items) {
        ProductView p = catalog.findProduct(item.productId())   // 公开接口
                .orElseThrow(() -> new OrderException(404, "商品不存在"));
        inventory.reserve(p.id(), item.quantity());               // 公开接口
        lines.add(new Line(p.id(), p.name(), p.price(), item.quantity()));
    }
    int discount = amount >= 300 ? 30 : 0;
    long orderId = insertOrder(userId, lines, amount, discount);
    // 只广播，不知道谁在听
    events.publishEvent(new OrderPlaced(orderId, userId, amount - discount));
    ...
}""", lang="java", title="order/internal/OrderManagement.java", size=17, type_speed=110)
s.say("看看Java版订单模块。查商品、扣库存，都只走对方的公开接口，没有一行库存表的SQL。")
s.add(code, at="Java版")
s.focus(code, [4, 6], at="公开接口")
s.add(Card(1070, 200, 320, 70, "不碰别人的 internal", icon="🔒", color=TEAL, size=21), at="没有一行")
s.say("最后只发布一个事件，它甚至不知道通知模块的存在。")
s.focus(code, [11, 12], at="发布")
s.add(Card(1070, 300, 320, 70, "只广播事件", icon="📣", color=PURPLE, size=21), at="只发布")
s.say("因为是同一个数据库，扣库存和写订单仍然在一个本地事务里，不用操心分布式事务。")
s.focus(code, [1], at="同一个数据库")
s.add(Card(1070, 420, 320, 90, "本地事务照样能用", sub="不用分布式事务", icon="🗄️", color=GREEN, size=21),
      at="本地事务")

# ---------------------------------------------------------------- 6. 事件不丢
s = v.scene("短信挂了，事件也不会丢", "事件登记表 = 进程内的发件箱")
s.say("产品经理还有个要求：短信服务挂了，不能影响下单，短信还必须最终发出去。")
tx = s.add(Panel(330, 360, 480, 360, "下单事务（一起提交）", AMBER), at="不能影响下单")
s.say("秘诀是一张事件登记表。下单时，订单和一条未完成的事件登记，在同一个事务里一起提交。")
s.add(Card(330, 280, 380, 70, "扣库存 · 写订单", icon="🧾", color=AMBER, size=21), at="订单")
reg = s.add(Card(330, 400, 380, 70, "登记：OrderPlaced 未完成", icon="📋", color=TEAL, size=20), at="事件登记")
sms = s.add(Node(960, 300, "通知模块", "📱", PURPLE, w=220, h=130), at="一起提交")
s.say("提交以后，通知模块在后台另一个事务里发短信。成功了，才把登记标记为完成。")
a = s.add(Arrow(reg, sms, label="提交后异步投递"), at="提交以后")
s.add(Flow(a, icon="📨", count=1, speed=0.5, size=8), at="后台")
s.say("如果短信服务挂了，下单照样返回两百，登记一直留着。修好以后重发一次，短信就补上了。")
s.add(Mark(960, 440, ok=False, size=56), at="挂了")
s.add(Card(960, 540, 380, 70, "下单 HTTP 200，登记还在", icon="✅", color=GREEN, size=21), at="返回两百")
s.add(Card(330, 600, 380, 64, "修好后重发：短信补上", icon="🔁", color=GREEN, size=21), at="重发一次")

# ---------------------------------------------------------------- 7. 跑起来
s = v.scene("跑一下范例", "Java 和 Python 输出一致")
s.say("跑一下范例，两个版本结果一样。")
rows = [("1", "正常下单", "HTTP 200，应付 568，短信已发", GREEN),
        ("2", "显示器库存不足", "HTTP 409，键盘没被扣，事件也没登记", AMBER),
        ("3", "短信服务挂了", "HTTP 200，待处理事件 1 个", RED),
        ("4", "修好后重发", "短信补上，待处理事件 0 个", GREEN)]
for k, (no, what, res, col) in enumerate(rows):
    if k == 0:
        s.say("正常下单，短信很快发出。库存不足时，扣库存、写订单、登记事件一起回滚。")
    if k == 2:
        s.say("短信挂了，下单照样成功，事件留在登记表里。修好以后重发，短信补上。")
    y = 200 + k * 110
    anchor = ["正常下单", "库存不足", "短信挂了", "重发"][k]
    s.add(Card(240, y, 320, 80, what, icon=["🛒", "📦", "📱", "🔁"][k], color=col, size=21), at=anchor)
    s.add(Text(440, y, res, 22, col, align="left"), at=anchor)
s.say("对比第一节的单体，短信一挂用户就看到五百零三。现在故障被关在了通知模块里。")
s.add(Bubble(1000, 585, "故障被关在通知模块里", w=360, color=TEAL, icon="🛡️"), at="故障被关在")

# ---------------------------------------------------------------- 8. 自动检查
s = v.scene("让边界自动生效", "Spring Modulith / import-linter")
s.say("边界只靠自觉，几个月就会被破坏。Java用Spring Modulith，一个测试检查所有模块。")
code = Code(60, 130, 640, 240, """class ModularityTest {
    @Test
    void 模块边界没有被破坏() {
        ApplicationModules.of(ShopApplication.class)
                          .verify();
    }
}""", lang="java", title="ModularityTest.java", size=18, type_speed=110)
s.add(code, at="Spring Modulith")
s.focus(code, [4, 5], at="一个测试")
s.say("我们故意让订单模块直接注入库存的内部类，测试马上失败，指出哪个模块用了别人的内部类型。")
s.add(Card(1000, 200, 460, 110, "Module 'order' depends on", sub="non-exposed type ...InventoryService", icon="🚨",
           color=RED, size=20), at="测试马上失败")
s.add(Mark(1000, 330, ok=False, size=50), at="内部类型")
s.say("Python用import-linter，下划线开头的内部文件只有本模块能导入，模块之间只能单向依赖。")
s.add(Card(380, 470, 640, 70, "private_modules：_internal 只有本模块能 import", icon="🐍", color=AMBER, size=19),
      at="下划线开头")
s.add(Card(380, 570, 640, 70, "layers：order 在上，catalog | inventory 在下", icon="🧱", color=AMBER, size=19),
      at="单向依赖")
s.add(Card(1000, 520, 360, 70, "放进 CI 自动跑", icon="🔁", color=GREEN, size=21), at="单向依赖")

# ---------------------------------------------------------------- 9. 好处与代价
s = v.scene("好处和代价", "边界换来的东西")
s.say("好处：业务边界清楚，模块内部随便改，本地事务照样能用，部署运维还是一个包，将来拆服务成本最低。")
s.add(Text(320, 150, "好处", 28, GREEN, bold=True), at="好处")
s.bullets(90, 210, [("🧭", "业务边界清楚"), ("🔧", "模块内部随便改"), ("🗄️", "本地事务照样能用"),
                    ("📦", "还是一个包，运维简单"), ("✂️", "将来拆服务成本最低")],
          ats=["业务边界清楚", "随便改", "本地事务", "一个包", "拆服务"], size=21, gap=72, max_w=440)
s.say("代价：划模块需要懂业务，不能随便跨表查询，事件带来几秒的延迟。而且还是一起部署、一起扩容。")
s.add(Text(960, 150, "代价", 28, RED, bold=True), at="代价")
s.bullets(700, 210, [("🤔", "划模块需要懂业务"), ("🚫", "不能随便跨表 JOIN"), ("⏳", "事件有几秒延迟"),
                     ("⚖️", "一起部署、一起扩容")],
          ats=["懂业务", "跨表查询", "几秒的延迟", "一起扩容"], size=21, gap=72, max_w=500)
s.add(Pulse((960, 426, 300, 40), RED, duration=3.0), at="一起扩容")

# ---------------------------------------------------------------- 10. 决策树
s = v.scene("什么时候选模块化单体", "以及什么时候该拆服务")
s.say("怎么选？接口很少、一两个人维护，分层就够了。")
s.tree({"q1": (640, 160, "接口很少、一两个人?", "q"),
        "l": (330, 290, "分层就够了", "a"),
        "q2": (900, 290, "业务能分块且边界稳定?", "q"),
        "l2": (620, 430, "先分层，稳定后再切", "n"),
        "q3": (1060, 430, "要独立扩容或发布?", "q"),
        "mm": (820, 570, "模块化单体（本节）", "a"),
        "ms": (1140, 570, "拆出那几块：微服务", "a")},
       [("q1", "l", "是"), ("q1", "q2", "否"), ("q2", "l2", "否"), ("q2", "q3", "是"), ("q3", "mm", "否"),
        ("q3", "ms", "是")],
       order=["q1", "l", "q2", "l2", "q3", "mm", "ms"],
       ats=["怎么选", "分层就够了", None, None, None, None, None], w=250, h=58, size=18)
s.say("业务能分成几块、边界也稳定，又没有独立扩容和独立发布的需要，模块化单体就是最划算的选择。")
s.say("单体里划错边界只是一次重构，微服务里划错可能要几个月。所以先用模块化单体把边界试出来。")

# ---------------------------------------------------------------- 11. 工具 + 总结
s = v.scene("相关工具", "模块化用到的框架")
s.say("相关工具：Java有Spring Modulith和ArchUnit，也可以用Maven多模块。Python用import-linter。")
tools = [("Spring Modulith", "🍃", GREEN, "定义模块 · 检查 · 事件登记"), ("ArchUnit", "🧱", RED, "无环、依赖规则"),
         ("Maven 多模块", "📦", ORANGE, "编译期硬边界"), ("import-linter", "🔍", AMBER, "Python 依赖契约"),
         ("Go internal 目录", "🐹", TEAL, "编译器强制"), ("Packwerk", "💎", PINK, "Shopify 的 Ruby 工具")]
ats = ["Spring Modulith", "ArchUnit", "Maven", "import-linter", "Go", "Packwerk"]
for k, (nm, ic, col, sub) in enumerate(tools):
    if k == 4:
        s.say("Go的internal目录由编译器强制。Shopify用自己开源的Packwerk，守住一个巨大的单体。")
    x = 230 + (k % 3) * 410
    y = 210 + (k // 3) * 140
    s.add(Card(x, y, 380, 104, nm, sub=sub, icon=ic, color=col, size=21), at=ats[k])
s.say("记住一句话：一次部署，按业务分模块，需要结果就调用，只是通知就广播，边界交给工具守。")
s.add(Card(640, 560, 1000, 80, "一次部署 · 按业务分模块 · 调用或广播 · 工具守边界", icon="🎯", color=AMBER, size=24),
      at="记住一句话")

if __name__ == "__main__":
    v.main("../ch02-03-modular-monolith.mp4")
