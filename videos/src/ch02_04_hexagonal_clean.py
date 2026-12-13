"""
第 2 章第 4 节视频：六边形架构 / 整洁架构，让业务核心不依赖任何工具

预览：python ch02_04_hexagonal_clean.py --preview /tmp/p.png
生成：python ch02_04_hexagonal_clean.py ../ch02-04-hexagonal-clean.mp4
"""
from explainer import (AMBER, BLUE, GREEN, ORANGE, PINK, PURPLE, RED, TEAL, Arrow, Bubble, Card, Code, Emoji, Flow,
                       Mark, Node, Panel, Pulse, Text, Video)

v = Video("第 2 章 · 宏观架构", "2.4 六边形 / 整洁架构", accent=PURPLE, accent2=TEAL)

# ---------------------------------------------------------------- 片头
v.cover("六边形架构 / 整洁架构", "让业务核心不依赖任何工具",
        "第二章第四节，六边形架构和整洁架构。这一节的主角，是依赖的方向。",
        ["🔷", "🔌", "🧅", "🧪"])

# ---------------------------------------------------------------- 1. 比喻
s = v.scene("先打个比方", "厨艺不该绑死在一口锅上")
s.say("餐厅开成了连锁店。总店的菜谱写着：用三号灶台的电磁炉，开到七档。分店设备不一样，菜就做不出来。")
s.add(Card(330, 220, 520, 90, "用 3 号灶台的电磁炉，开到 7 档", icon="📜", color=RED, size=21), at="总店的菜谱")
s.add(Mark(330, 330, ok=False, size=56), at="做不出来")
s.say("好的菜谱只写需要什么：大火，五花肉三百克。火从哪来，肉从哪来，由每家店自己接上去。")
s.add(Card(950, 220, 520, 90, "大火，五花肉 300 克", icon="📗", color=GREEN, size=22), at="好的菜谱")
s.add(Mark(950, 330, ok=True, size=56), at="需要什么")
src = s.add(Card(950, 450, 240, 64, "燃气灶 / 电磁炉", icon="🔥", color=ORANGE, size=19), at="火从哪来")
s.add(Card(950, 540, 240, 64, "仓库 / 供应商", icon="🥩", color=TEAL, size=19), at="肉从哪来")
s.say("点单也一样，前台、外卖、电话，进了厨房都是同一张标准点菜单。这就是端口与适配器。")
for k, (t, ic) in enumerate([("前台", "🛎️"), ("外卖", "🛵"), ("电话", "☎️")]):
    s.add(Card(150, 450 + k * 70, 200, 56, t, icon=ic, color=BLUE, size=19), at=t)
s.add(Card(430, 520, 240, 70, "标准点菜单", icon="🧾", color=PURPLE, size=21), at="标准点菜单")

# ---------------------------------------------------------------- 2. 痛点
s = v.scene("痛点：业务被数据库绑架", "分层架构的依赖方向")
s.say("回顾分层架构：控制器调业务层，业务层调数据访问层，数据访问层连数据库。")
c = s.add(Card(200, 300, 220, 80, "Controller", icon="🛎️", color=BLUE, size=21), at="控制器")
sv = s.add(Card(500, 300, 220, 80, "Service 业务", icon="👨‍🍳", color=AMBER, size=21), at="业务层")
r = s.add(Card(800, 300, 220, 80, "Repository", icon="📦", color=TEAL, size=21), at="数据访问层")
d = s.add(Node(1090, 300, "MySQL", "🗄️", TEAL, w=150, h=120), at="连数据库")
s.add(Arrow(c, sv), at="业务层")
s.add(Arrow(sv, r), at="数据访问层")
s.add(Arrow(r, d), at="连数据库")
s.say("问题是：最值钱的业务规则，反而依赖最容易变的技术细节。")
s.add(Pulse((500, 300, 230, 90), RED, duration=3.0), at="最值钱")
s.say("于是测规则得先起数据库，换个框架业务代码跟着改，业务类贴满框架注解。")
s.bullets(180, 430, [("🐢", "测规则：先起数据库，几秒一个"), ("🔧", "换 ORM：业务代码跟着改"),
                     ("🏷️", "业务类贴满 @Transactional、@Entity")],
          ats=["先起数据库", "换个框架", "框架注解"], size=21, gap=60, max_w=700)

# ---------------------------------------------------------------- 3. 结构
s = v.scene("六边形长什么样", "业务在中间，外界通过端口接进来")
s.say("六边形架构把业务核心放在正中间，里面是领域对象和用例，它不认识任何框架和数据库。")
core = s.add(Panel(640, 380, 380, 380, "业务核心", PURPLE), at="正中间")
s.add(Card(640, 330, 250, 70, "用例 PlaceOrder", icon="⚙️", color=PURPLE, size=20), at="用例")
s.add(Card(640, 430, 250, 70, "领域 Order 满减", icon="💎", color=PURPLE, size=20), at="领域对象")
s.say("核心对外开两种口子。入站端口说明系统能做什么，网页、命令行、测试，都是从这里驱动它的入站适配器。")
pin = s.add(Card(470, 380, 44, 160, "", color=GREEN, size=16), at="入站端口")
s.add(Text(470, 600, "入站端口", 20, GREEN, bold=True), at="入站端口")
ins = [("Web 控制器", "🌐"), ("命令行", "⌨️"), ("测试", "🧪")]
for k, (t, ic) in enumerate(ins):
    a = s.add(Card(170, 260 + k * 120, 210, 64, t, icon=ic, color=BLUE, size=19), at="入站适配器")
    s.add(Arrow(a, pin), at="入站适配器")
s.say("出站端口说明核心需要外界提供什么，比如存订单、发短信。内存、数据库、短信平台，都是插上去的出站适配器。")
pout = s.add(Card(810, 380, 44, 160, "", color=ORANGE, size=16), at="出站端口")
s.add(Text(810, 600, "出站端口", 20, ORANGE, bold=True), at="出站端口")
outs = [("内存", "🧠"), ("数据库", "🗄️"), ("短信平台", "📱")]
for k, (t, ic) in enumerate(outs):
    a = s.add(Card(1100, 260 + k * 120, 210, 64, t, icon=ic, color=TEAL, size=19), at="出站适配器")
    s.add(Arrow(a, pout, dashed=True, label="实现" if k == 0 else ""), at="出站适配器")

# ---------------------------------------------------------------- 4. 依赖倒置
s = v.scene("依赖倒置：倒置了什么", "源代码的依赖方向反过来了")
s.say("关键在依赖倒置。分层里，订单服务直接依赖数据库仓储这个具体类。")
s.add(Text(330, 160, "分层", 26, RED, bold=True), at="分层里")
a1 = s.add(Card(330, 250, 340, 70, "OrderService", icon="👨‍🍳", color=AMBER, size=21), at="订单服务")
b1 = s.add(Card(330, 420, 340, 70, "JdbcOrderRepository", icon="🗄️", color=TEAL, size=20), at="具体类")
s.add(Arrow(a1, b1, color=RED, label="依赖"), at="直接依赖")
s.say("六边形里，订单仓储变成一个接口，由业务核心定义，用业务的语言命名。数据库适配器反过来实现它。")
s.add(Text(950, 160, "六边形", 26, GREEN, bold=True), at="六边形里")
a2 = s.add(Card(950, 250, 340, 70, "PlaceOrderService", icon="⚙️", color=PURPLE, size=20), at="六边形里")
p2 = s.add(Card(950, 380, 340, 70, "OrderRepository 接口", icon="🔌", color=PURPLE, size=20), at="一个接口")
b2 = s.add(Card(950, 530, 340, 70, "JdbcOrderRepository", icon="🗄️", color=TEAL, size=20), at="反过来实现")
s.add(Arrow(a2, p2, label="依赖"), at="一个接口")
s.add(Arrow(b2, p2, color=GREEN, label="实现"), at="反过来实现")
s.say("运行时调用还是业务到数据库，但代码的依赖方向倒过来了。规则只有一条：依赖从外往里。")
s.add(Bubble(330, 560, "依赖只能从外往里", w=320, color=GREEN, icon="🎯"), at="从外往里")

# ---------------------------------------------------------------- 5. 端口代码
s = v.scene("端口：用业务的语言", "StockRepository / Transactions")
code = Code(60, 130, 760, 470, """// 出站端口：库存。只管存取，「够不够」由业务核心判断
public interface StockRepository {
    int quantityOf(long productId);
    void save(long productId, int quantity);
}

// 出站端口：事务。边界由业务决定，实现交给适配器
public interface Transactions {
    <T> T inTransaction(Supplier<T> work);
}

# Python：用 Protocol，适配器不用继承
class StockRepository(Protocol):
    def quantity_of(self, product_id: int) -> int: ...
    def save(self, product_id: int, quantity: int) -> None: ...""", lang="java",
            title="application/port/out", size=17, type_speed=110)
s.say("看看代码。库存端口只有两个方法，查数量和保存数量，够不够由核心来判断。")
s.add(code, at="看看代码")
s.focus(code, [2, 3, 4], at="两个方法")
s.say("事务也是一个端口。一起成功是业务要求，但怎么实现事务是技术细节，所以核心不用贴事务注解。")
s.focus(code, [8, 9], at="事务也是")
s.add(Card(1060, 240, 380, 80, "核心里没有 @Transactional", icon="🚫", color=RED, size=20), at="不用贴")
s.say("Python用Protocol来定义端口，适配器不用继承，只要方法对得上就行。")
s.focus(code, [12, 13, 14], at="Protocol")
s.add(Card(1060, 380, 380, 80, "Protocol：方法对得上就行", icon="🐍", color=AMBER, size=20), at="对得上")

# ---------------------------------------------------------------- 6. 换适配器
s = v.scene("一个开关，换掉存储", "组装根 + STORAGE 环境变量")
s.say("组装根是唯一认识所有适配器的地方。STORAGE等于memory，插内存适配器；等于db，插数据库适配器。")
root = s.add(Card(640, 190, 420, 80, "组装根 ShopConfig / main.py", icon="🧩", color=PURPLE, size=21), at="组装根")
mem = s.add(Card(330, 330, 380, 80, "STORAGE=memory", sub="InMemoryOrderRepository", icon="🧠", color=BLUE, size=21),
            at="memory")
db = s.add(Card(950, 330, 380, 80, "STORAGE=db", sub="H2 / SQLite 文件库", icon="🗄️", color=TEAL, size=21),
           at="等于db")
s.add(Arrow(root, mem), at="memory")
s.add(Arrow(root, db), at="等于db")
s.say("跑一下范例，两种存储的输出一字不差：应付五百六十八，库存不足四百零九，鼠标已回滚。")
s.add(Card(640, 460, 760, 64, "HTTP 200 应付 568 · HTTP 409 库存不足 · 鼠标已回滚", icon="🟰", color=GREEN, size=20),
      at="一字不差")
s.say("那区别在哪？重启一下。数据库里的订单还在，内存里的订单没了。业务行为归核心，存储特性归适配器。")
s.add(Card(330, 570, 380, 64, "重启后：订单 1 还在", icon="✅", color=GREEN, size=20), at="订单还在")
s.add(Card(950, 570, 380, 64, "重启后：订单 1 没了", icon="❌", color=RED, size=20), at="订单没了")

# ---------------------------------------------------------------- 7. 测试
s = v.scene("最实在的收益：测试", "同一组测试，两种适配器各跑一遍")
s.say("六边形最实在的收益是测试。同一组用例测试，用参数化的方式，插上内存和数据库适配器各跑一遍。")
code = Code(60, 130, 760, 330, """@pytest.fixture(params=[make_memory, make_sqlite],
                ids=["内存适配器", "SQLite 适配器"])
def shop(request):
    db, products, stock, orders = request.param()
    sms = RecordingNotifier()      # 假短信：只记下来
    return PlaceOrderService(products, stock, orders,
                             sms, tx=db), stock, orders, sms""", lang="python",
            title="tests/test_place_order.py", size=18, type_speed=110)
s.add(code, at="参数化")
s.focus(code, [1, 2], at="各跑一遍")
s.say("短信换成只记录不发送的假适配器。不起服务器，不连真数据库。")
s.focus(code, [5], at="假适配器")
s.say("九个测试，四十毫秒跑完。Java版也一样，在内存和H2上各跑一遍。")
s.add(Card(1060, 220, 360, 100, "9 passed in 0.04s", sub="Python · pytest", icon="⚡", color=GREEN, size=23),
      at="四十毫秒")
s.add(Card(1060, 360, 360, 100, "Tests run: 11", sub="Java · 内存 + H2", icon="☕", color=GREEN, size=23),
      at="Java版")
s.add(Card(440, 550, 760, 64, "测试本身也是一个入站适配器", icon="🧪", color=PURPLE, size=21), at="各跑一遍。")

# ---------------------------------------------------------------- 8. 规则检查
s = v.scene("让规矩自动生效", "ArchUnit / import-linter")
s.say("规矩同样交给工具。ArchUnit自带洋葱架构规则，再加一条：业务核心不许依赖Spring和JDBC。")
code = Code(60, 130, 700, 300, """onionArchitecture()
    .domainModels("..domain..")
    .applicationServices("..application..")
    .adapter("web",    "..adapter.in.web..")
    .adapter("memory", "..adapter.out.memory..")
    .adapter("jdbc",   "..adapter.out.jdbc..")""", lang="java", title="HexagonalArchitectureTest.java",
            size=18, type_speed=110)
s.add(code, at="洋葱架构规则")
s.add(Card(1020, 190, 440, 70, "核心不依赖 Spring / JDBC", icon="🚧", color=AMBER, size=20), at="不许依赖")
s.say("有人图省事，在用例上贴了事务注解，测试马上失败，代码合不进主干。")
s.add(Card(1020, 300, 440, 90, "@Transactional 贴在用例上", sub="Architecture Violation", icon="🚨", color=RED,
           size=20), at="贴了事务注解")
s.add(Mark(1020, 430, ok=False, size=50), at="合不进主干")
s.say("Python用import-linter：依赖从外往里，适配器之间互不依赖，核心不许导入FastAPI和sqlite三。")
s.add(Card(410, 500, 700, 60, "layers：main → adapters → application → domain", icon="🧅", color=AMBER, size=19),
      at="依赖从外往里")
s.add(Card(410, 580, 700, 60, "independence：web、memory、sqlite、sms 互不依赖", icon="🧱", color=AMBER, size=19),
      at="互不依赖")
s.add(Card(1020, 540, 380, 64, "forbidden：fastapi、sqlite3", icon="🚫", color=RED, size=19), at="不许导入")

# ---------------------------------------------------------------- 9. 一家人
s = v.scene("六边形、洋葱、整洁", "名字不同，规则一样")
s.say("六边形、洋葱、整洁架构是一家人，核心规则都是业务在中间，依赖从外往里。")
s.table(80, 150, [300, 300, 140, 380], ["名字", "提出者", "年份", "侧重点"],
        [["六边形（端口与适配器）", "Alistair Cockburn", "2005", "内外之分，端口与适配器"],
         ["洋葱架构", "Jeffrey Palermo", "2008", "一圈一圈往里"],
         ["整洁架构", "Robert C. Martin", "2012", "四个同心圆 + 依赖规则"]],
        ats=["六边形", "洋葱", "整洁架构"], row_h=70, size=20)
s.say("六边形这个形状没有特别含义，边数只是为了方便画端口。记住依赖规则，名字随便叫。")
s.add(Emoji(400, 520, "🔷", 90, float_amp=3), at="形状")
s.add(Bubble(840, 520, "记住依赖规则就够了", w=360, color=GREEN, icon="🎯"), at="名字随便叫")

# ---------------------------------------------------------------- 10. 好处与代价
s = v.scene("好处和代价", "多出来的接口值不值")
s.say("好处：业务规则毫秒级测试，技术可以换，入口可以加，业务代码干净，还能推迟技术决策。")
s.add(Text(320, 150, "好处", 28, GREEN, bold=True), at="好处")
s.bullets(90, 210, [("⚡", "规则测试毫秒级"), ("🔄", "技术可以换"), ("➕", "入口可以加"), ("🧼", "业务代码干净"),
                    ("⏳", "推迟技术决策")],
          ats=["毫秒级", "技术可以换", "入口可以加", "干净", "推迟"], size=21, gap=72, max_w=440)
s.say("代价：文件多了一倍，要写转换代码，新人要时间理解。增删改查里它纯属负担。")
s.add(Text(960, 150, "代价", 28, RED, bold=True), at="代价")
s.bullets(700, 210, [("📂", "文件多了一倍：14 → 27"), ("🔁", "要写对象转换"), ("🎓", "新人要时间理解"),
                     ("🧱", "增删改查里纯属负担")],
          ats=["多了一倍", "转换", "新人", "纯属负担"], size=21, gap=72, max_w=500)
s.add(Pulse((960, 426, 300, 40), RED, duration=3.0), at="纯属负担")

# ---------------------------------------------------------------- 11. 决策树
s = v.scene("什么时候选六边形", "不必全系统统一")
s.say("怎么选？如果主要是增删改查，业务规则很少，分层就够了。")
s.tree({"q1": (640, 160, "主要是增删改查?", "q"),
        "l": (330, 290, "分层就够了", "a"),
        "q2": (900, 290, "规则复杂或多个入口?", "q"),
        "l2": (620, 430, "分层 + 规则进领域对象", "n"),
        "q3": (1060, 430, "依赖会换或测试太慢?", "q"),
        "h": (840, 570, "六边形 / 整洁（本节）", "a"),
        "h2": (1150, 570, "轻量六边形", "a")},
       [("q1", "l", "是"), ("q1", "q2", "否"), ("q2", "l2", "否"), ("q2", "q3", "是"), ("q3", "h", "是"),
        ("q3", "h2", "否")],
       order=["q1", "l", "q2", "l2", "q3", "h", "h2"],
       ats=["怎么选", "分层就够了", None, None, None, None, None], w=250, h=58, size=18)
s.say("规则复杂、入口多、依赖会换，或者测试被数据库拖慢，就用六边形。")
s.say("不必全系统统一。订单、计价这种复杂模块用六边形，商品目录这种简单模块用分层。")

# ---------------------------------------------------------------- 12. 工具 + 总结
s = v.scene("相关工具", "六边形用到的工具")
s.say("相关工具：ArchUnit检查依赖方向，jMolecules标注端口和适配器，Testcontainers用真数据库测适配器。")
tools = [("ArchUnit", "🧱", RED, "onionArchitecture"), ("jMolecules", "🏷️", PURPLE, "标注端口与适配器"),
         ("Testcontainers", "🐳", BLUE, "真数据库测适配器"), ("import-linter", "🔍", AMBER, "Python 依赖契约"),
         ("typing.Protocol", "🐍", TEAL, "轻量定义端口"), ("Spring @Bean", "🍃", GREEN, "只在组装根里装配")]
ats = ["ArchUnit", "jMolecules", "Testcontainers", "import-linter", "Protocol", "组装根"]
for k, (nm, ic, col, sub) in enumerate(tools):
    if k == 3:
        s.say("Python用import-linter和Protocol。依赖注入只出现在组装根里。")
    x = 230 + (k % 3) * 410
    y = 210 + (k // 3) * 140
    s.add(Card(x, y, 380, 104, nm, sub=sub, icon=ic, color=col, size=21), at=ats[k])
s.say("记住一句话：业务在中间，依赖从外往里，数据库和框架都是可以换的插头。")
s.add(Card(640, 560, 1000, 80, "业务在中间 · 依赖从外往里 · 技术都是插头", icon="🎯", color=PURPLE, size=25),
      at="记住一句话")

if __name__ == "__main__":
    v.main("../ch02-04-hexagonal-clean.mp4")
