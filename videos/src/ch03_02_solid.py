"""
第 3 章第 2 节视频：SOLID 五原则（约 4.5 分钟）

预览：python ch03_02_solid.py --preview /tmp/ch3_p.png
生成：python ch03_02_solid.py ../ch03-02-solid.mp4
"""
from explainer import (AMBER, BLUE, GREEN, MUTED, ORANGE, PINK, PURPLE, RED, TEAL, Arrow, Bubble, Card, Code,
                       Emoji, Flow, Mark, Panel, Pulse, Text, Video)


def Node(x, y, label, icon="", color=BLUE, w=170, h=140, sub="", size=24):
    """架构图节点：图标在上、名字在下。图标缩小一点，避免压住文字。"""
    return Card(x, y, w, h, label, sub, icon, color, layout="col", size=size, icon_size=h * 0.32)


v = Video("第 3 章 · 模块级设计", "3.2 SOLID 五原则", accent=PURPLE, accent2=TEAL)

v.cover("SOLID 五原则", "每条都配一个电商反例和正例",
        "第三章第二节，SOLID 五原则。上一节说了目标是高内聚低耦合，这一节把它变成五条可以检查的规则。",
        ["🧱", "🔌", "🧑‍🍳", "📦"])

# ---------------------------------------------------------------- 0. 总览
s = v.scene("五个字母，五条规则", "Bob 大叔总结的经验")
s.say("五条原则的首字母，拼起来正好是英文单词 SOLID，坚固的意思。")
letters = [("S", "单一职责", "一个类只有一个修改理由", BLUE), ("O", "开闭", "加功能靠加代码", GREEN),
           ("L", "里氏替换", "子类能无缝顶替父类", AMBER), ("I", "接口隔离", "别逼人实现用不上的方法", PINK),
           ("D", "依赖倒置", "业务依赖接口，不依赖技术", PURPLE)]
cards = []
for i, (ch, name, desc, c) in enumerate(letters):
    cards.append(s.add(Card(140 + i * 250, 260, 220, 150, ch, name, "", c, layout="col", size=60, sub_size=24),
                       at=0.1 + i * 0.12))
s.say("单一职责，开闭，里氏替换，接口隔离，依赖倒置。我们一条一条，用电商的例子讲。")
for i, (ch, name, desc, c) in enumerate(letters):
    s.add(Text(140 + i * 250, 375, desc, 20, c, max_w=220), at=["单一职责", "开闭", "里氏替换", "接口隔离", "依赖倒置"][i])
s.add(Bubble(640, 560, "原则是用来解释经验的，不是用来背的", w=520, color=TEAL, icon="💡", tail=None), at="电商的例子")

# ---------------------------------------------------------------- S
s = v.scene("S 单一职责：一个类，一个修改理由", "开电子发票")
s.say("凉菜师傅只管凉菜。要是让他同时管收银、管进货，谁有事都来找他，黄瓜切到一半就被叫走了。")
s.add(Emoji(200, 300, "🧑‍🍳", 130, float_amp=3), at="凉菜师傅")
s.add(Bubble(470, 190, "来收个银！", w=200, color=AMBER, tail="left"), at="收银")
s.add(Bubble(470, 300, "货到了，签个字！", w=240, color=AMBER, tail="left"), at="进货")
s.add(Bubble(470, 410, "黄瓜还没切完……", w=240, color=RED, tail="left"), at="切到一半")
s.say("代码也一样。一个发票类，又算税，又排版，又存档。财务、运营、运维三拨人都来改它。")
bad = s.add(Card(930, 200, 440, 100, "BadInvoice", "算税 + 排版 + 存档", "🧾", RED, size=26), at="发票类")
s.add(Card(760, 330, 170, 60, "财务", icon="💰", color=AMBER, size=20), at="财务")
s.add(Card(940, 330, 170, 60, "运营", icon="🎨", color=AMBER, size=20), at="运营")
s.add(Card(1120, 330, 170, 60, "运维", icon="🛠️", color=AMBER, size=20), at="运维")
s.add(Pulse(bad, RED, duration=2.5), at="都来改它")
s.say("拆成算税、排版、存档三个类，财务改税率只动一个类，运营换成 HTML 样式也碰不到税率。")
s.add(Card(760, 460, 175, 80, "TaxCalculator", "算税", "🧮", GREEN, size=18), at="算税")
s.add(Card(940, 460, 175, 80, "Formatter", "排版", "🎨", GREEN, size=18), at="排版")
s.add(Card(1120, 460, 175, 80, "Archive", "存档", "🗄️", GREEN, size=18), at="存档")
s.add(Mark(940, 570, True, 50), at="只动一个类")

# ---------------------------------------------------------------- O
s = v.scene("O 开闭：加功能靠加代码，不靠改代码", "积分活动")
s.say("厨房墙上的插座是标准的。新买一台咖啡机，插上就能用，不用拆墙重新布线。")
s.add(Emoji(160, 300, "🔌", 110), at="插座")
s.add(Emoji(330, 300, "☕", 100, float_amp=3), at="咖啡机")
s.add(Text(250, 420, "对扩展开放，对修改关闭", 26, GREEN, bold=True), at="插上就能用")
s.say("积分活动一个月一个。坏写法是每次都在同一个方法里加一个 if，越改越怕。")
s.add(Card(250, 490, 380, 80, "points() 里第 N 个 if", "每月改一次，每次全量回归", "😰", RED, size=20), at="加一个 if")
s.say("好写法是每个活动写成一条规则。新活动周五会员日，只新增一个类，计算器一行都不用改。")
code = s.add(Code(500, 140, 740, 450, """interface PointsRule {
    long apply(Order order, long current);
}

// 新活动：只新增这一个类
class FridayRule implements PointsRule {
    public long apply(Order o, long current) {
        return "FRI".equals(o.day()) ? current + 50 : current;
    }
}

class PointsCalculator {          // 对修改关闭
    long points(Order o) {
        long p = 0;
        for (PointsRule r : rules) p = r.apply(o, p);
        return p;
    }
}""", "java", "OcpDemo.java", size=16, type_speed=90), at="每个活动")
s.focus(code, [5, 6, 7, 8, 9, 10], at="周五会员日")
s.focus(code, [12, 13, 14, 15], at="计算器")
s.say("但别一开始就到处预留扩展点。同一个地方第二次因为同类需求被修改时，再动手也不迟。")
s.add(Bubble(250, 590, "等第二颗子弹再穿防弹衣", w=380, color=AMBER, icon="🛡️", tail=None), at="第二次")

# ---------------------------------------------------------------- L
s = v.scene("L 里氏替换：子类要守住父类的承诺", "售后退款")
s.say("炒锅师傅请假，派来替班的人必须真会炒菜。来个只会煮面的，出菜流程就卡住了。")
s.add(Emoji(160, 260, "🧑‍🍳", 100), at="炒锅师傅")
s.add(Emoji(160, 420, "🍜", 90, float_amp=3), at="只会煮面")
s.add(Text(160, 520, "替班的必须真会炒", 22, AMBER, bold=True), at="出菜流程")
s.say("代码里，支付父类承诺能退款。微信能退，可货到付款的钱在快递员手里，退款只能抛异常。")
parent = s.add(Node(700, 200, "Payment", "💳", BLUE, w=260, h=120, sub="承诺：能退款"), at="支付父类")
wx = s.add(Node(520, 420, "微信支付", "💚", GREEN, w=220, h=120, sub="原路退回"), at="微信能退")
cod = s.add(Node(880, 420, "货到付款", "🚚", RED, w=220, h=120, sub="抛异常"), at="货到付款")
s.add(Arrow(wx, parent, color=MUTED), at="微信能退")
s.add(Arrow(cod, parent, color=MUTED), at="货到付款")
s.add(Mark(660, 420, True, 44), at="微信能退")
s.add(Mark(1020, 420, False, 44), at="抛异常")
s.say("售后批量退款跑到一半就崩了。正确做法是把能退款单独做成一个接口，只有真能退的才实现它。")
s.add(Bubble(1120, 230, "批量退款崩溃！", w=240, color=RED, icon="💥", tail=None), at="崩了")
s.add(Card(700, 560, 520, 76, "interface Refundable", "只有做得到的才实现，编译期就拦住", "🔒", GREEN, size=22),
      at="单独做成一个接口")

# ---------------------------------------------------------------- I
s = v.scene("I 接口隔离：接口要小而专", "接入多家物流")
s.say("招聘广告写着：会切配、会炒菜、会做甜点、还要会修冰箱。来应聘的面点师只好假装会修冰箱。")
s.add(Card(300, 230, 460, 170, "招聘：厨师", "会切配、会炒菜、会做甜点、会修冰箱、会开叉车……", "📜", AMBER, size=24),
      at="招聘广告")
s.add(Emoji(300, 420, "🥟", 70), at="面点师")
s.add(Bubble(300, 520, "我……也会修冰箱", w=260, color=AMBER, tail=None), at="假装")
s.say("物流接口也一样。一个胖接口要求下运单、查轨迹、报关、冷链温度。同城跑腿做不到，冷链温度只好返回零度，冰淇淋都化了。")
fat = s.add(Card(900, 200, 520, 110, "FatLogistics", "下运单 · 查轨迹 · 报关 · 冷链温度", "🐘", RED, size=24),
            at="胖接口")
s.add(Card(900, 340, 520, 80, "同城跑腿", "冷链温度 = 0℃（假数据）", "🛵", RED, size=22), at="同城跑腿")
s.add(Emoji(1120, 340, "🍦", 54, float_amp=3), at="冰淇淋")
s.say("按调用方需要的能力拆开：发货、冷链、报关各是一个小接口。生鲜发货只接收有冷链的承运商。")
s.add(Card(730, 480, 180, 70, "Shipping", "发货", "📦", GREEN, size=20), at="发货")
s.add(Card(920, 480, 180, 70, "ColdChain", "冷链", "❄️", GREEN, size=20), at="冷链")
s.add(Card(1110, 480, 180, 70, "Customs", "报关", "🛃", GREEN, size=20), at="报关")
s.add(Text(920, 570, "生鲜发货：Shipping & ColdChain", 22, GREEN, bold=True), at="生鲜发货")

# ---------------------------------------------------------------- D
s = v.scene("D 依赖倒置：业务定接口，技术来适配", "跨境汇率")
s.say("厨房灶台接的是国标燃气接口。标准是厨房定的，燃气公司来适配，换公司不用改灶台。")
s.add(Emoji(150, 280, "🔥", 90), at="灶台")
s.add(Text(150, 380, "国标接口", 22, GREEN, bold=True), at="国标燃气接口")
s.add(Emoji(150, 480, "🏭", 70), at="燃气公司")
s.say("坏写法：定价服务直接 new 银行的汇率 SDK。想测一下换算，必须真的联网。")
a = s.add(Node(470, 220, "跨境定价", "💱", TEAL, w=220, h=120), at="定价服务")
b = s.add(Node(870, 220, "银行 SDK", "🏦", RED, w=220, h=120, sub="要联网、要密钥"), at="银行的汇率")
ar = s.add(Arrow(a, b, color=RED, label="直接 new"), at="直接 new")
s.add(Flow(ar, color=RED, icon="🌐", count=2, speed=0.6), at="联网")
s.say("好写法：定价业务自己定义一个汇率提供者接口，银行实现和固定汇率实现都去实现它。依赖的箭头倒过来了。")
i2 = s.add(Card(640, 400, 380, 80, "ExchangeRateProvider", "由业务定义", "📐", GREEN, size=22), at="汇率提供者接口")
s.add(Arrow(a, i2, color=GREEN, label="只认接口"), at="汇率提供者接口")
b1 = s.add(Node(430, 550, "银行实现", "🏦", BLUE, w=200, h=100), at="银行实现")
b2 = s.add(Node(850, 550, "固定汇率", "🧪", AMBER, w=200, h=100, sub="测试用"), at="固定汇率")
s.add(Arrow(b1, i2, color=BLUE, dashed=True), at="银行实现")
s.add(Arrow(b2, i2, color=AMBER, dashed=True), at="固定汇率")
s.add(Bubble(1100, 420, "箭头倒过来了", w=220, color=GREEN, icon="🔄", tail="left"), at="倒过来了")

# ---------------------------------------------------------------- D 代码
s = v.scene("依赖倒置的 Python 代码", "dip.py")
s.say("看 Python 版本。业务类只依赖一个协议，构造方法把实现传进来。")
code = s.add(Code(50, 130, 720, 470, """class ExchangeRateProvider(Protocol):
    # 由业务定义，说业务的语言
    def rate(self, from_ccy, to_ccy) -> Decimal: ...

class CrossBorderPriceService:
    def __init__(self, rates: ExchangeRateProvider):
        self.rates = rates          # 只认接口

    def cny_price_cents(self, usd_cents):
        return _round(usd_cents * self.rates.rate("USD", "CNY"))

# 测试：注入固定汇率，不联网
test = CrossBorderPriceService(FixedRateProvider("7.00"))
assert test.cny_price_cents(1999) == 13993""", "python", "dip.py", size=17, type_speed=90), at="Python")
s.focus(code, [1, 2, 3], at="协议")
s.focus(code, [6, 7], at="构造方法")
s.say("测试的时候，传一个固定汇率进去。不联网，结果可预期，一毫秒跑完。")
s.focus(code, [12, 13, 14], at="固定汇率")
s.add(Card(1000, 250, 380, 90, "联网次数：0", "测试不再依赖银行", "✅", GREEN, size=24), at="不联网")
s.add(Card(1000, 380, 380, 90, "换一家银行？", "新写一个实现，业务不动", "🏦", BLUE, size=24), at="结果可预期")
s.say("注意，只对数据库、外部服务这种跨越边界的依赖这样做。纯计算的类，直接 new 就好。")
s.add(Bubble(1000, 520, "别给每个类都配一个接口", w=360, color=AMBER, icon="⚠️", tail=None), at="直接 new")

# ---------------------------------------------------------------- 优劣
s = v.scene("每条原则：不用的痛，用过头的代价", "对比表")
s.say("每条原则都有两面：不遵守会痛，用过头也会痛。我们从单一职责一路看到依赖倒置。")
s.table(60, 140, [110, 380, 380, 290], ["", "不遵守的痛", "用过头的代价", "什么时候较真"], [
    ["S", "改 A 坏 B，多人改一个文件", "类爆炸，一件事拆散到多处", "一个文件被不同需求反复改"],
    ["O", "核心代码每次需求都改", "到处是用不上的扩展点", "同一处第二次被同类需求改"],
    ["L", "到处 instanceof，运行时崩", "拆出一堆细碎接口", "设计继承和公共接口时"],
    ["I", "空实现、假数据", "接口碎片化，读代码要拼图", "实现类能力差别很大时"],
    ["D", "测试连库连网，换技术改业务", "每个类都配一个接口", "依赖跨越边界时"],
], ats=["两面", "不遵守", "用过头", "单一职责", "依赖倒置"], row_h=68, size=20)
s.say("记住，原则是手段，不是目标。好改、好测、好懂，才是目标。")
s.add(Text(640, 590, "原则是手段，不是目标", 26, AMBER, bold=True), at="手段")

# ---------------------------------------------------------------- 框架例子
s = v.scene("你天天在用的 SOLID", "Spring 与 Python 生态")
s.say("其实你天天在用这些原则。Spring 的依赖注入是依赖倒置，Servlet Filter 和拦截器是开闭原则，Spring Data 的仓储接口一层层继承，是接口隔离。")
s.add(Panel(330, 340, 560, 420, "Spring / Java", ORANGE), at="Spring")
s.add(Card(330, 210, 480, 76, "IoC 依赖注入", "D：业务只声明需要什么", "🌱", ORANGE, size=21), at="依赖注入")
s.add(Card(330, 300, 480, 76, "Servlet Filter / 拦截器", "O：加功能 = 加一个过滤器", "🚦", ORANGE, size=21), at="Servlet")
s.add(Card(330, 390, 480, 76, "CrudRepository 层次", "I：只继承你需要的那层", "🗂️", ORANGE, size=21), at="Spring Data")
s.add(Card(330, 480, 480, 76, "TransactionManager", "D：JDBC、JPA 各自实现", "🔁", ORANGE, size=21), at="一层层继承")
s.say("Python 这边，数据库接口规范是依赖倒置，collections abc 里的小接口是接口隔离，FastAPI 的 Depends 让测试能换掉依赖。")
s.add(Panel(950, 340, 560, 420, "Python", BLUE), at="Python")
s.add(Card(950, 210, 480, 76, "DB-API 规范", "D：sqlite3、psycopg 都遵守", "🗃️", BLUE, size=21), at="数据库接口规范")
s.add(Card(950, 300, 480, 76, "collections.abc", "I：Sized、Iterable 各管一件", "🧩", BLUE, size=21), at="小接口")
s.add(Card(950, 390, 480, 76, "FastAPI Depends", "D：测试时一键替换", "⚡", BLUE, size=21), at="Depends")
s.add(Card(950, 480, 480, 76, "logging.Handler", "O：加一个输出目的地", "📝", BLUE, size=21), at="换掉依赖")

# ---------------------------------------------------------------- 什么时候较真
s = v.scene("什么时候该较真？", "信号清单")
s.say("核心业务模块，会存在很多年、被很多人改，这时候要较真。代码经常变、单元测试写不出来，也是信号。")
s.bullets(80, 200, [("✅", "核心模块：订单、支付、库存"), ("✅", "每个月都有新需求"), ("✅", "公共库、平台接口"),
                    ("✅", "单元测试写不出来")], ats=["核心业务模块", "很多人改", "经常变", "测试写不出来"],
          size=24, gap=70, max_w=480)
s.say("一次性脚本、原型验证、一年没改过的代码，写清楚就行，不必刻意套原则。")
s.bullets(700, 200, [("💤", "一次性脚本、临时报表"), ("💤", "原型验证"), ("💤", "一两个人的小项目"),
                     ("💤", "一年没改过的代码")], ats=["一次性脚本", "原型验证", "原型验证", "一年没改过"],
          size=24, gap=70, max_w=480)
s.add(Text(640, 540, "原则是手段，目标是：好改、好测、好懂", 28, AMBER, bold=True), at="不必刻意")

# ---------------------------------------------------------------- 总结
s = v.scene("一句话总结")
s.say("单一职责分清责任，开闭让变化点能扩展，里氏替换保证子类守承诺，接口隔离让接口够小，依赖倒置让业务依赖接口。")
for i, (ch, name, desc, c) in enumerate(letters):
    s.add(Card(140 + i * 250, 250, 220, 120, ch, name, "", c, layout="col", size=48, sub_size=22),
          at=["单一职责", "开闭", "里氏替换", "接口隔离", "依赖倒置"][i])
s.say("它们最终都指向同一个目标：高内聚，低耦合。下一节，我们看八个最常用的设计模式。")
s.add(Card(640, 450, 620, 90, "目标：高内聚，低耦合", "改一处，不牵连别处", "🎯", TEAL, size=28), at="同一个目标")
s.add(Emoji(640, 570, "👉", 50, float_amp=4), at="下一节")

if __name__ == "__main__":
    v.main("../ch03-02-solid.mp4")
