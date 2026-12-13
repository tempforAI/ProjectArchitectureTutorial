"""
第 3 章第 1 节视频：什么是好代码，高内聚、低耦合（约 4 分钟）

预览：python ch03_01_cohesion_coupling.py --preview /tmp/ch3_p.png
生成：python ch03_01_cohesion_coupling.py ../ch03-01-cohesion-coupling.mp4
"""
from explainer import (AMBER, BLUE, GREEN, MUTED, ORANGE, PINK, PURPLE, RED, TEAL, Arrow, Bars, Bubble, Card,
                       Code, Emoji, Flow, Mark, Panel, Pulse, Text, Video)

def Node(x, y, label, icon="", color=BLUE, w=170, h=140, sub="", size=24):
    """架构图节点：图标在上、名字在下。图标缩小一点，避免压住文字。"""
    return Card(x, y, w, h, label, sub, icon, color, layout="col", size=size, icon_size=h * 0.32)


v = Video("第 3 章 · 模块级设计", "3.1 高内聚 低耦合", accent=TEAL, accent2=PURPLE)

# ---------------------------------------------------------------- 片头
v.cover("高内聚，低耦合", "什么样的代码才叫好代码",
        "第三章第一节。我们来聊一个最基本的问题：什么样的代码，才叫好代码？答案就是六个字，高内聚，低耦合。",
        ["🍳", "🔪", "🧩", "🔌"])

# ---------------------------------------------------------------- 1. 比喻：乱厨房
s = v.scene("先看一个乱糟糟的厨房", "一个人包办一切")
s.say("想象一个厨房，只有一个大师傅。切菜、炒菜、做甜点、洗碗、收银，全是他一个人。")
chef = s.add(Emoji(330, 330, "👨‍🍳", 150, float_amp=4), at="大师傅")
tasks = [("切菜", "🔪", 140, 170), ("炒菜", "🔥", 520, 170), ("甜点", "🍰", 120, 470), ("洗碗", "🧽", 540, 470),
         ("收银", "💰", 330, 560)]
for i, (t, ic, x, y) in enumerate(tasks):
    s.add(Card(x, y, 160, 62, t, icon=ic, color=RED, size=22), at=["切菜", "炒菜", "做甜点", "洗碗", "收银"][i])
s.say("隔壁面点师傅缺高汤，直接拿勺子去他锅里舀。他一换汤底，面点全变味了。")
s.add(Emoji(900, 260, "👩‍🍳", 110), at="面点师傅")
spoon = s.add(Arrow((850, 280), (420, 300), color=RED, label="伸手舀汤", curve=-0.25, dashed=True), at="拿勺子")
s.add(Flow(spoon, color=RED, count=2, speed=0.6, icon="🥄"), at="舀")
s.add(Bubble(960, 450, "他换了汤底，我的面全毁了！", w=380, color=RED, icon="😱"), at="变味")

# ---------------------------------------------------------------- 2. 比喻：分好工位
s = v.scene("再看一个分好工位的厨房", "各管一摊，传菜口交接")
s.say("好的厨房会分工位。切配台只管切，炒锅只管炒，面点台只管面点。")
n1 = s.add(Node(230, 300, "切配台", "🔪", BLUE, w=190, h=150, sub="只管切"), at="切配台")
n2 = s.add(Node(640, 300, "炒锅", "🔥", ORANGE, w=190, h=150, sub="只管炒"), at="炒锅")
n3 = s.add(Node(1050, 300, "面点台", "🥟", PINK, w=190, h=150, sub="只管面点"), at="面点台")
s.say("工位之间不伸手，只通过传菜口交接。切好的料放上去，谁来拿都行。")
a1 = s.add(Arrow(n1, n2, color=GREEN, label="传菜口"), at="传菜口")
a2 = s.add(Arrow(n2, n3, color=GREEN, label="出菜单"), at="交接")
s.add(Flow(a1, color=GREEN, icon="🥕", count=2), at="切好的料")
s.add(Flow(a2, color=GREEN, icon="📋", count=2), at="谁来拿")
s.say("每个工位里的东西都为同一件事服务，这叫高内聚。工位之间只靠传菜口说话，这叫低耦合。")
s.add(Card(400, 520, 420, 80, "高内聚", "一个工位只干一类事", "🎯", TEAL, size=26), at="高内聚")
s.add(Card(880, 520, 420, 80, "低耦合", "工位之间只靠接口交接", "🔌", PURPLE, size=26), at="低耦合")

# ---------------------------------------------------------------- 3. 内聚怎么判断
s = v.scene("内聚：一个类在干几件事？", "一句话测试")
s.say("判断内聚有个简单方法：用一句不带「和」字的话，说出这个类是干什么的。")
good = s.add(Card(330, 230, 480, 100, "PriceCalculator", "算订单应付多少钱", "🧮", GREEN, size=26), at="一句")
s.add(Mark(640, 230, True, 60), at="干什么")
s.say("算价格的类，一句话就说完了。可是这个订单服务，要说下单和算价和扣库存和发短信和导出报表和重置密码。")
bad = s.add(Card(330, 400, 480, 100, "OrderService", "下单 和 算价 和 发短信 和 报表 和 密码……", "🐙", RED,
                 size=26), at="订单服务")
s.add(Mark(640, 400, False, 60), at="重置密码")
s.add(Pulse(bad, RED, duration=3), at="和扣库存")
s.say("换个问法也行：这个类会因为几种不同的原因被修改？原因越多，内聚越差。")
s.add(Bubble(980, 230, "运营改折扣，要改它", w=300, color=AMBER, tail="left"), at="几种")
s.add(Bubble(980, 320, "短信换厂商，要改它", w=300, color=AMBER, tail="left"), at="不同的原因")
s.add(Bubble(980, 410, "报表加一列，也要改它", w=300, color=AMBER, tail="left"), at="被修改")
s.add(Text(980, 520, "原因越多，内聚越差", 30, RED, bold=True), at="内聚越差")

# ---------------------------------------------------------------- 4. 耦合的方式
s = v.scene("耦合：改了 A，B 要不要跟着改", "从紧到松")
s.say("耦合躲不掉，下单一定要用到库存和通知。我们要管的，是耦合的方式。")
k1 = s.add(Node(640, 360, "下单", "🛒", TEAL, w=180, h=140), at="下单")
k2 = s.add(Node(260, 360, "库存", "📦", BLUE, w=180, h=140), at="库存")
k3 = s.add(Node(1020, 360, "通知", "🔔", PURPLE, w=180, h=140), at="通知")
k4 = s.add(Arrow(k1, k2, color=MUTED, label="必须用"), at="库存")
k5 = s.add(Arrow(k1, k3, color=MUTED, label="必须用"), at="通知")
k6 = s.add(Text(640, 530, "依赖躲不掉，要管的是「怎么依赖」", 28, AMBER, bold=True), at="耦合的方式")
s.say("从最紧到最松，大概是这几种。")
for k in (k1, k2, k3, k4, k5, k6):
    s.hide(k)
s.table(50, 150, [160, 360, 270, 100], ["方式", "电商里的样子", "后果", "评价"], [
    ["内容耦合", "订单模块直接改库存表", "库存加了新规则它不知道", "❌"],
    ["公共耦合", "五个类共用一个全局 Map", "谁改坏的查不出来", "❌"],
    ["控制耦合", "传 notifyType 控制对方分支", "调用方要懂对方内部", "⚠️"],
    ["数据耦合", "只传 city、weight", "清清楚楚", "✅"],
    ["消息耦合", "发事件或调接口，不认人", "最松，但流程不直观", "✅"],
], ats=["最紧", "最紧", "这几种", "这几种", "这几种"], row_h=66, size=21)
s.say("前三种要消灭，后两种可以放心用。还有一种最常见的：在方法里直接 new 一个短信客户端。")
s.add(Card(1090, 230, 260, 90, "new SmsGateway()", "最隐蔽的紧耦合", "⛓️", RED, size=20), at="直接 new")

# ---------------------------------------------------------------- 5. 痛点：上帝类
s = v.scene("痛点：一个什么都管的上帝类", "BadVersion.java")
s.say("来看一个真实的反面教材。下单方法从校验写到发短信，七件事挤在一起。")
code = s.add(Code(50, 130, 700, 470, """public String placeOrder(String userId, String level,
        Map<String,Integer> items, String coupon, String notifyType) {
    // 2. 查库存：直接读表
    // 3. 算价格：折扣、优惠券搅在一起
    if ("GOLD".equals(level)) total = total * 90 / 100;
    if ("MINUS20".equals(coupon) && total >= 10000) total -= 2000;
    // 4. 扣库存：直接改表
    stockTable.put(sku, stockTable.get(sku) - qty);
    // 5. 手工拼 SQL
    sqlLog.add("INSERT INTO t_order ...");
    // 6. 发通知：直接 new 具体的类
    if ("sms".equals(notifyType)) {
        new SmsGateway().send(phone, "订单已创建");
    }
    return orderId + ":" + total;
}""", "java", "BadVersion.java", size=16, type_speed=70), at="反面教材")
s.say("我只想测一下金卡九折算得对不对，可算价藏在中间，只能真的下一单。")
s.focus(code, [5, 6], at="金卡九折")
s.add(Emoji(1000, 220, "🧪", 80), at="测一下")
s.say("结果库存被扣了，还真的发出一条短信，花了钱。")
s.focus(code, [8, 13], at="库存被扣")
cnt_card = s.add(Card(1000, 360, 360, 90, "短信已发送", "扣费 0.05 元", "📱", RED, size=24), at="发出一条短信")
s.add(Pulse(cnt_card, RED, duration=2.5), at="花了钱")
s.say("想把短信换成微信，也只能钻进这个方法里改，改错一行，扣库存就出事故。")
s.focus(code, [12, 13, 14], at="换成微信")
s.add(Bubble(1000, 510, "改一处，怕碰坏七处", w=320, color=AMBER, icon="😰", tail=None), at="改错一行")

# ---------------------------------------------------------------- 6. 拆分
s = v.scene("拆分：按「变化的原因」分组", "一个原因，一个类")
s.say("拆分之前，先给每段代码问一句：你会因为什么被修改？一个原因，就是一个类。")
god = s.add(Card(640, 330, 360, 120, "OrderService", "七件事挤在一起", "🐙", RED, size=28), at="拆分之前")
s.say("算钱的，变成价格计算器。库存、订单存储、通知，这三样要和外部世界打交道，各藏到一个接口后面。")
s.hide(god, at="算钱的")
center = s.add(Node(640, 470, "下单流程", "🧑‍💼", TEAL, w=200, h=130, sub="只管先后顺序"), at="算钱的")
c1 = s.add(Node(170, 220, "价格计算器", "🧮", GREEN, w=200, h=130, sub="纯计算"), at="价格计算器")
c2 = s.add(Node(480, 200, "库存", "📦", BLUE, w=180, h=120, sub="接口"), at="库存")
c3 = s.add(Node(800, 200, "订单存储", "🗄️", BLUE, w=180, h=120, sub="接口"), at="订单存储")
c4 = s.add(Node(1110, 220, "通知", "🔔", PURPLE, w=200, h=130, sub="接口"), at="通知")
s.say("剩下的下单流程只负责编排：先查库存，再算钱，再扣库存，保存，最后通知。它像厨房的领班，自己不切也不炒。")
for i, c in enumerate([c2, c1, c3, c4]):
    ar = s.add(Arrow(center, c, color=TEAL, curve=0.0), at=["先查库存", "再算钱", "保存", "最后通知"][i])
    s.add(Flow(ar, color=AMBER, count=1, speed=0.7), at=["先查库存", "再算钱", "保存", "最后通知"][i])
s.add(Emoji(860, 500, "📋", 60, float_amp=3), at="领班")

# ---------------------------------------------------------------- 7. 关键代码
s = v.scene("关键代码：依赖从外面传进来", "good_version.py")
s.say("这是拆分后的 Python 版本。注意构造方法：库存、算价、存储、通知，全部从外面传进来，而不是在里面 new。")
code = s.add(Code(50, 130, 690, 470, """class PlaceOrderService:
    def __init__(self, inventory, calculator,
                 repository, notifier):
        # 依赖从外面传进来，换实现时这个类一行不改
        self.inventory = inventory
        self.calculator = calculator
        self.repository = repository
        self.notifier = notifier

    def place(self, user_id, level, items, coupon):
        for item in items:
            if not self.inventory.has(item.sku, item.quantity):
                raise RuntimeError(f"{item.sku} 库存不足")
        total = self.calculator.total(items, level, coupon)
        ...
        self.notifier.order_placed(order)
        return order""", "python", "good_version.py", size=16, type_speed=80), at="Python")
s.focus(code, [2, 3, 4], at="构造方法")
s.say("通知用的是 notifier 接口，它只说订单已创建，不说用短信还是微信。")
s.focus(code, [16], at="notifier")
sms = s.add(Card(1000, 220, 320, 80, "SmsNotifier", "短信", "📱", BLUE, size=22), at="短信")
s.say("产品经理说改成微信？新写一个微信通知类，传进去就行，下单流程零改动。测试的时候，再传一个什么都不发的假通知器。")
s.add(Card(1000, 330, 320, 80, "WeChatNotifier", "新增一个类", "💬", GREEN, size=22), at="新写一个")
s.add(Card(1000, 440, 320, 80, "FakeNotifier", "测试专用，不花钱", "🧪", AMBER, size=22), at="假通知器")
s.add(Text(1000, 540, "PlaceOrderService：0 行改动", 24, GREEN, bold=True), at="零改动")

# ---------------------------------------------------------------- 8. 用数字说话
s = v.scene("用数字说话：给类做个体检", "measure.py")
s.say("代码目录里有个小工具，用一个叫 LCOM4 的指标量内聚：把共用数据的方法连成一堆，数一数有几堆。")
s.add(Card(330, 200, 520, 90, "LCOM4 = 1", "所有方法围着同一批数据转", "🟢", GREEN, size=26), at="LCOM4")
s.add(Card(330, 320, 520, 90, "LCOM4 ≥ 2", "类里藏着几个不相干的类", "🔴", RED, size=26), at="有几堆")
s.say("坏版本的订单服务得了二分，重置密码和下单毫无交集。拆分之后，每个类都是一分，也没有直接 new 任何具体类。")
s.add(Bars(700, 200, [("上帝类", 2, RED), ("价格计算器", 1, GREEN), ("下单流程", 1, GREEN), ("通知", 1, GREEN)],
           max_value=2, length=300, label_w=160, gap=80, bar_h=40), at="二分")
s.say("指标是体温计，不是医生。它帮你发现可疑的地方，最后还要靠人来判断。")
s.add(Bubble(640, 520, "指标用来发现问题，判断还得靠人", w=460, color=TEAL, icon="🌡️", tail=None), at="体温计")

# ---------------------------------------------------------------- 9. 优劣对比
s = v.scene("拆分不是免费的", "拆到什么程度算够")
s.say("拆分有代价。我们把不拆、合理拆、拆过头放在一起比一比。")
s.table(80, 150, [220, 280, 280, 280], ["", "不拆", "合理拆", "拆过头"], [
    ["读懂一个功能", "读完整个大类", "看类名就知道", "十几个文件跳来跳去"],
    ["改一个规则", "怕碰坏别的", "只动一个类", "一个规则散在五处"],
    ["单元测试", "几乎没法写", "好写", "大多在测转发"],
    ["代码量", "最少", "多三到五成", "翻倍"],
], ats=["不拆", "合理拆", "拆过头", "比一比"], row_h=70, size=21, highlight_col=2, highlight_color=GREEN)
s.say("注意最后一列：一件事被拆成五个十行的小类，内聚反而又变差了。一件事放在一个地方，不多也不少。")
s.add(Text(640, 540, "一件事放在一个地方，不多也不少", 30, AMBER, bold=True), at="不多也不少")

# ---------------------------------------------------------------- 10. 决策树
s = v.scene("什么时候该动手拆？", "决策树")
s.say("看到一个让你难受的类，先问它最近经常被修改吗？不常改的代码，乱一点也不疼。常改的话，再问能不能一句话说清它干什么，说不清，就按变化的原因拆开。说得清，再看有没有直接 new 外部服务，有就抽成接口注入进来。")
s.tree({
    "q1": (640, 170, "最近经常被修改？", "q"),
    "a0": (300, 290, "先别动", "x"),
    "q2": (900, 290, "一句话说得清它干什么？", "q"),
    "a1": (620, 420, "按变化原因拆类", "a"),
    "q3": (1060, 420, "直接 new 外部服务？", "q"),
    "a2": (860, 550, "抽接口，构造注入", "a"),
    "a3": (1160, 550, "挺好，别为拆而拆", "a"),
}, [("q1", "a0", "否"), ("q1", "q2", "是"), ("q2", "a1", "说不清"), ("q2", "q3", "说得清"),
    ("q3", "a2", "有"), ("q3", "a3", "没有")],
    order=["q1", "a0", "q2", "a1", "q3", "a2", "a3"],
    ats=["经常被修改", "乱一点也不疼", "一句话说清", "拆开", "直接 new", "注入进来", 0.97], w=240, h=60, size=19)
s.add(Emoji(160, 470, "🤔", 110, float_amp=4), at="让你难受")

# ---------------------------------------------------------------- 11. 工具
s = v.scene("别全凭感觉：这些工具帮你量", "点名")
s.say("Java 这边，用 SonarQube 体检代码，用 ArchUnit 把不许依赖写成测试，CI 一违反就变红。")
s.add(Panel(330, 330, 540, 380, "Java", ORANGE), at="Java")
s.add(Card(330, 220, 460, 80, "SonarQube / SonarLint", "类太大、方法太长、重复代码", "🩺", ORANGE, size=22), at="SonarQube")
s.add(Card(330, 320, 460, 80, "ArchUnit", "依赖规则写成单元测试", "🧱", ORANGE, size=22), at="ArchUnit")
s.add(Card(330, 420, 460, 80, "Spring 依赖注入", "构造器注入，参数多了就该拆", "🌱", ORANGE, size=22), at="CI")
s.say("Python 这边，用 pylint 和 radon 查复杂度，用 import-linter 守住模块边界，FastAPI 的 Depends 帮你注入依赖。")
s.add(Panel(950, 330, 540, 380, "Python", BLUE), at="Python")
s.add(Card(950, 220, 460, 80, "pylint / radon", "复杂度、类太大", "🔍", BLUE, size=22), at="pylint")
s.add(Card(950, 320, 460, 80, "import-linter", "禁止的导入写进配置", "🚧", BLUE, size=22), at="import-linter")
s.add(Card(950, 420, 460, 80, "FastAPI Depends", "测试时一键换成假的", "⚡", BLUE, size=22), at="Depends")

# ---------------------------------------------------------------- 12. 总结
s = v.scene("一句话总结")
s.say("高内聚，让一个变化只落在一个地方。低耦合，让这个地方的变化不传染给别人。")
s.add(Card(640, 220, 760, 100, "高内聚：一个变化，只落在一个地方", "", "🎯", TEAL, size=28), at="高内聚")
s.add(Card(640, 350, 760, 100, "低耦合：一处变化，不传染给别人", "", "🔌", PURPLE, size=28), at="低耦合")
s.say("最实用的两个动作：把纯计算抽出来，把外部依赖藏到接口后面。下一节，我们用 SOLID 五原则把这些经验变成规则。")
s.add(Text(400, 500, "① 抽出纯计算", 28, GREEN, bold=True), at="纯计算")
s.add(Text(880, 500, "② 外部依赖藏到接口后", 28, GREEN, bold=True), at="接口后面")
s.add(Emoji(640, 570, "👉", 50, float_amp=4), at="下一节")

if __name__ == "__main__":
    v.main("../ch03-01-cohesion-coupling.mp4")
