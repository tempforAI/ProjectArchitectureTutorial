"""
第 2 章第 2 节视频：分层架构，前台、后厨、仓库各管一摊

预览：python ch02_02_layered.py --preview /tmp/p.png
生成：python ch02_02_layered.py ../ch02-02-layered.mp4
"""
from explainer import (AMBER, BLUE, GREEN, MUTED, ORANGE, PINK, PURPLE, RED, TEAL, Arrow, Bubble, Card, Code, Emoji,
                       Flow, Mark, Node, Panel, Pulse, Text, Video)

v = Video("第 2 章 · 宏观架构", "2.2 分层架构", accent=TEAL, accent2=PURPLE)

# ---------------------------------------------------------------- 片头
v.cover("分层架构", "前台、后厨、仓库各管一摊",
        "第二章第二节，分层架构。小面馆变成了大餐厅，我们来看看怎么分工。",
        ["🛎️", "👨‍🍳", "📦", "🧱"])

# ---------------------------------------------------------------- 1. 比喻
s = v.scene("先打个比方", "大餐厅的分工")
s.say("小面馆生意好了，换成了大餐厅。老板把店分成三块：前台、后厨、仓库。")
fr = s.add(Node(220, 290, "前台", "🛎️", BLUE, w=200, h=150, sub="点单 · 上菜 · 收钱"), at="前台")
kt = s.add(Node(640, 290, "后厨", "👨‍🍳", AMBER, w=200, h=150, sub="按菜谱做菜"), at="后厨")
wh = s.add(Node(1060, 290, "仓库", "📦", TEAL, w=200, h=150, sub="食材出库入库"), at="仓库")
a1 = s.add(Arrow(fr, kt, label="要一道菜"), at="分成三块")
a2 = s.add(Arrow(kt, wh, label="要食材"), at="分成三块")
s.say("服务员只管点单上菜，不进后厨；厨师只管做菜；仓库管理员只管食材，你要多少给多少。")
s.add(Flow(a1, icon="📝", count=2, speed=0.5, size=8), at="服务员")
s.add(Flow(a2, icon="🥩", count=2, speed=0.5, size=8), at="仓库管理员")
s.say("还有一条铁规矩：只能一层一层往下找。服务员不能自己溜进仓库拿一块肉。")
bad = s.add(Arrow(fr, wh, color=RED, curve=0.7, dashed=True, label="溜进仓库"), at="溜进仓库")
s.add(Mark(820, 470, ok=False, size=64), at="拿一块肉")
s.add(Text(640, 170, "只能往下找", 24, GREEN, bold=True), at="铁规矩")

# ---------------------------------------------------------------- 2. 痛点
s = v.scene("痛点：代码搅在一起", "2.1 的控制器越写越大")
s.say("回顾上一节，下单方法里既有HTTP，又有满减规则，又有直接改库存的代码，全搅在一起。")
box = s.add(Panel(330, 340, 480, 380, "ShopController", RED), at="下单方法")
s.add(Card(330, 240, 380, 70, "HTTP：解析请求、状态码", icon="🌐", color=BLUE, size=21), at="HTTP")
s.add(Card(330, 340, 380, 70, "业务：满 300 减 30", icon="🧮", color=AMBER, size=21), at="满减规则")
s.add(Card(330, 440, 380, 70, "数据：直接改库存", icon="🗄️", color=TEAL, size=21), at="直接改库存")
s.add(Emoji(560, 170, "🌀", 64, float_amp=4), at="全搅在一起")
s.say("几个月后需求来了：凌晨要有定时任务自动下单，满减要改规则，数据库要换成MySQL，还要写单元测试。")
s.bullets(650, 200, [("⏰", "定时任务也要下单：只好复制一份"), ("✏️", "改满减：在 HTTP 和 SQL 之间翻找"),
                     ("🔄", "换数据库：十几个地方要改"), ("🧪", "写测试：得先启动 Web 服务器")],
          ats=["定时任务", "满减要改规则", "换成MySQL", "单元测试"], size=22, gap=80, max_w=520)
s.say("根源只有一个：不同性质的代码没有分开。分层的思路很朴素，按技术职责把代码切成几层。")
s.add(Bubble(900, 560, "按技术职责切成几层", w=330, color=GREEN, icon="✂️"), at="切成几层")

# ---------------------------------------------------------------- 3. 结构
s = v.scene("分层架构长什么样", "经典三层 + 领域对象")
s.say("经典的三层是这样的。最上面是表现层，也就是Controller，只管HTTP。")
app = s.add(Panel(470, 395, 600, 420, "一个应用进程（仍然是单体）", TEAL, dashed=True), at="经典的三层")
c = s.add(Card(470, 255, 460, 80, "表现层 Controller", sub="HTTP ⇄ 业务调用", icon="🛎️", color=BLUE, size=23),
          at="表现层")
s.say("中间是业务层Service，下单的规则和事务都在这里。下面是数据访问层Repository，只管存取数据。")
sv = s.add(Card(470, 385, 460, 80, "业务层 Service", sub="规则 · 事务边界", icon="👨‍🍳", color=AMBER, size=23),
           at="业务层")
rp = s.add(Card(470, 515, 460, 80, "数据访问层 Repository", sub="只管 SQL 读写", icon="📦", color=TEAL, size=23),
           at="数据访问层")
f1 = s.add(Arrow(c, sv), at="业务层")
f2 = s.add(Arrow(sv, rp), at="数据访问层")
db = s.add(Node(1030, 515, "MySQL", "🗄️", TEAL, w=150, h=120), at="存取数据")
f3 = s.add(Arrow(rp, db, label="SQL"), at="存取数据")
s.add(Flow(f1, count=1, speed=0.6), at="存取数据")
s.add(Flow(f2, count=1, speed=0.6), at="存取数据")
s.say("唯一的规则是依赖向下：上层可以调下层，下层绝不能反过来调上层，也不能跳层。")
s.add(Card(1030, 255, 300, 80, "依赖只能向下", icon="⬇️", color=GREEN, size=23), at="依赖向下")
s.add(Arrow((830, 470), (830, 280), color=RED, dashed=True, label="反向调用"), at="反过来")
s.add(Mark(930, 375, ok=False, size=50), at="不能跳层")

# ---------------------------------------------------------------- 4. Controller 代码
s = v.scene("表现层：只管 HTTP", "OrderController.java")
code = Code(60, 130, 760, 470, """@PostMapping("/orders")
public Order placeOrder(@RequestBody PlaceOrderRequest req) {
    // 1. 把 HTTP 请求翻译成业务层的参数
    List<OrderService.Item> items = req.items().stream()
        .map(i -> new OrderService.Item(i.productId(), i.quantity()))
        .toList();
    // 2. 调用业务层，这里没有一行业务规则
    return orderService.placeOrder(req.userId(), items);
}

@ExceptionHandler(BusinessException.class)
public ResponseEntity<?> onError(BusinessException e) {
    HttpStatus status = switch (e.kind()) {   // 3. 翻译成状态码
        case NOT_FOUND -> HttpStatus.NOT_FOUND;
        case CONFLICT  -> HttpStatus.CONFLICT;
        default        -> HttpStatus.BAD_REQUEST;
    };
    return ResponseEntity.status(status).body(Map.of("error", e.getMessage()));
}""", lang="java", title="controller/OrderController.java", size=17, type_speed=100)
s.say("先看Java的表现层。它只做三件事：第一，把HTTP请求翻译成业务层的参数。")
s.add(code, at="先看Java")
s.focus(code, [3, 4, 5, 6], at="第一")
s.add(Card(1040, 200, 380, 80, "① 请求 → 业务参数", icon="📥", color=BLUE, size=22), at="第一")
s.say("第二，调用业务层，这里没有一行业务规则。")
s.focus(code, [7, 8], at="第二")
s.add(Card(1040, 310, 380, 80, "② 调用业务层", icon="➡️", color=AMBER, size=22), at="第二")
s.say("第三，业务层抛出的错误只说是哪一类，比如库存冲突。翻译成HTTP四百零九，是表现层的事。")
s.focus(code, [13, 14, 15, 16], at="第三")
s.add(Card(1040, 420, 380, 80, "③ 错误 → 状态码", icon="🔢", color=RED, size=22), at="第三")
s.add(Text(1040, 520, "业务层不知道 HTTP 的存在", 22, GREEN), at="四百零九")

# ---------------------------------------------------------------- 5. Service 代码
s = v.scene("业务层：只管规则", "services/__init__.py")
code = Code(60, 130, 800, 470, """class OrderService:
    def place_order(self, user_id, items):
        with self._tx.transaction():          # 事务边界在业务层
            lines = []
            for item in items:
                p = self._products.find_by_id(item.product_id)
                left = self._stock.find_quantity(p.id)
                if left < item.quantity:       # 够不够，是业务判断
                    raise BusinessError(CONFLICT, "库存不足")
                self._stock.update_quantity(p.id, left - item.quantity)
                lines.append(OrderLine(p.id, p.name, p.price, item.quantity))
            amount = sum(l.subtotal for l in lines)
            order = self._orders.insert(user_id, lines, amount,
                                        calc_discount(amount))
            self._notifications.send_sms(user_id, "订单已创建")
            return order""", lang="python", title="app/services/__init__.py", size=17, type_speed=100)
s.say("再看Python的业务层。它不导入任何Web框架，也不写一行SQL，只调用数据访问层的方法。")
s.add(code, at="再看Python")
s.add(Card(1070, 200, 330, 70, "不 import fastapi", icon="🚫", color=RED, size=22), at="Web框架")
s.add(Card(1070, 290, 330, 70, "不写 SQL", icon="🚫", color=RED, size=22), at="一行SQL")
s.say("事务边界定在这一层，因为扣库存和写订单必须一起成功，这是业务的要求。")
s.focus(code, [3], at="事务边界")
s.say("库存够不够也在这里判断。数据访问层只管改，你让它改成几，它就改成几。")
s.focus(code, [7, 8, 9, 10], at="库存够不够")
s.add(Card(1070, 420, 330, 90, "可以不启动服务器", sub="pytest 毫秒级跑完", icon="🧪", color=GREEN, size=22),
      at="你让它改成几")

# ---------------------------------------------------------------- 6. 请求穿过各层
s = v.scene("一次下单穿过各层", "服务端日志")
s.say("我们跑一下范例，看看服务端日志。一个请求从表现层进来，一层一层往下走。")
lc = s.add(Card(200, 200, 260, 74, "表现层", icon="🛎️", color=BLUE, size=22), at="表现层进来")
ls = s.add(Card(200, 340, 260, 74, "业务层", icon="👨‍🍳", color=AMBER, size=22), at="一层一层")
lr = s.add(Card(200, 480, 260, 74, "数据访问层", icon="📦", color=TEAL, size=22), at="往下走")
d1 = s.add(Arrow(lc, ls), at="一层一层")
d2 = s.add(Arrow(ls, lr), at="往下走")
s.add(Flow(d1, count=1, speed=0.5, icon="📨", size=8), at="往下走")
s.add(Flow(d2, count=1, speed=0.5, icon="📨", size=8), at="往下走")
logs = [("[controller] POST /orders 收到请求", BLUE, 0), ("[service] 开始下单，用户 u1", AMBER, 1),
        ("[repository] SELECT * FROM product ...", TEAL, 2), ("[repository] UPDATE stock SET quantity = 8", TEAL, 2),
        ("[repository] INSERT INTO orders ... 568", TEAL, 2), ("[service] 发短信给 u1", AMBER, 1),
        ("[controller] 返回 200，订单 1", BLUE, 0)]
s.say("查商品，扣库存，写订单，都在数据访问层。然后回到业务层发短信，最后由表现层返回两百。")
for i, (t, col, ind) in enumerate(logs):
    s.add(Text(430 + ind * 34, 170 + i * 52, t, 20, col, align="left"),
          at=["查商品", "查商品", "查商品", "扣库存", "写订单", "发短信", "返回两百"][i])
s.say("如果库存不够，业务层抛出冲突，数据访问层回滚，表现层翻译成四百零九。每一层都只做自己的事。")
s.add(Text(430, 545, "[repository] ROLLBACK  →  [controller] 返回 409", 20, RED, align="left"), at="回滚")

# ---------------------------------------------------------------- 7. 规则自动检查
s = v.scene("让规则自动生效", "ArchUnit / import-linter")
s.say("规则只写在文档里，半年后一定会被破坏。所以要把分层规则写成测试，Java用ArchUnit。")
code = Code(60, 130, 700, 330, """@ArchTest
static final ArchRule layers = layeredArchitecture()
    .consideringOnlyDependenciesInLayers()
    .layer("Controller").definedBy("..controller..")
    .layer("Service").definedBy("..service..")
    .layer("Repository").definedBy("..repository..")
    .whereLayer("Controller").mayNotBeAccessedByAnyLayer()
    .whereLayer("Service").mayOnlyBeAccessedByLayers("Controller")
    .whereLayer("Repository").mayOnlyBeAccessedByLayers("Service");""",
            lang="java", title="LayeredArchitectureTest.java", size=17, type_speed=110)
s.add(code, at="ArchUnit")
s.focus(code, [9], at="ArchUnit")
s.say("我们故意在控制器里直接注入库存仓储，跳过业务层。一跑测试，马上失败，代码合不进主干。")
s.add(Card(1020, 190, 420, 80, "Controller → Repository", sub="跳过业务层", icon="😈", color=RED, size=21),
      at="直接注入")
s.add(Card(1020, 330, 420, 90, "Architecture Violation", sub="Tests run: 5, Failures: 1", icon="🚨", color=RED,
           size=21), at="马上失败")
s.add(Mark(1020, 460, ok=False, size=56), at="合不进主干")
s.say("Python用import-linter，在配置文件里写契约。把这两个检查放进CI，规则就能长期守住。")
s.add(Card(410, 540, 700, 70, "import-linter：app.api is not allowed to import app.repositories", icon="🐍",
           color=AMBER, size=19), at="import-linter")
s.add(Card(1020, 560, 300, 64, "放进 CI 自动跑", icon="🔁", color=GREEN, size=21), at="放进CI")

# ---------------------------------------------------------------- 8. 放哪一层
s = v.scene("每一层该放什么", "拿不准就查这张表")
s.say("写代码时拿不准放哪一层，就查这张表。")
s.table(70, 140, [380, 230, 230, 290], ["这段代码", "表现层", "业务层", "数据访问层"],
        [["解析 JSON、读参数", "✅", "❌", "❌"],
         ["格式校验（手机号）", "✅", "兜底", "❌"],
         ["库存够不够、怎么算钱", "❌", "✅", "❌"],
         ["开启事务", "❌", "✅", "❌"],
         ["写 SQL", "❌", "❌", "✅"],
         ["HTTP 状态码", "✅", "❌", "❌"]],
        ats=["查这张表", None, None, None, None, None], row_h=62, size=22)
s.say("一个小技巧：问自己，入口从HTTP换成定时任务，这段代码还要吗？要，就别放在表现层。")
s.add(Bubble(1000, 570, "换成定时任务还要吗？", w=330, color=AMBER, icon="🤔"), at="一个小技巧")

# ---------------------------------------------------------------- 9. 好处与代价
s = v.scene("好处和代价", "分层不是银弹")
s.say("分层的好处：职责清楚，业务可以复用，好测试，换数据库的影响集中在一层，而且人人都懂。")
s.add(Text(320, 150, "好处", 28, GREEN, bold=True), at="分层的好处")
s.bullets(90, 210, [("🧭", "职责清楚，看目录就知道在哪"), ("♻️", "业务可复用：HTTP、定时任务都能调"),
                    ("🧪", "业务层可以单独测试"), ("🔌", "换数据库影响集中在一层"), ("🎓", "人人都懂，门槛低")],
          ats=["职责清楚", "复用", "好测试", "换数据库", "人人都懂"], size=21, gap=72, max_w=440)
s.say("代价是：代码变多，很多方法只是原样转交。最要命的是，它仍然是单体，故障传染和资源争抢一点没变。")
s.add(Text(960, 150, "代价", 28, RED, bold=True), at="代价是")
s.bullets(700, 210, [("📄", "代码变多，DTO 转来转去"), ("🕳️", "污水池：原样转交"),
                     ("⚠️", "仍然是单体：短信挂了照样拖垮下单")],
          ats=["代码变多", "原样转交", "仍然是单体"], size=21, gap=72, max_w=500)
s.add(Pulse((960, 354, 300, 40), RED, duration=3.5), at="一点没变")

# ---------------------------------------------------------------- 10. 坑：横切没有业务边界
s = v.scene("最大的坑：只横切，不纵切", "业务边界消失")
s.say("分层只切了横向的刀。可是在每一层内部，订单、库存、商品的代码全挤在一起。")
for i, (n, col) in enumerate([("controller", BLUE), ("service", AMBER), ("repository", TEAL)]):
    s.add(Card(330, 200 + i * 120, 480, 90, n + "：订单 · 库存 · 商品", color=col, size=22), at="横向的刀")
s.say("时间一长，订单服务直接改库存表，用户服务直接查订单表，想拆的时候发现到处都是线。")
s.add(Arrow((585, 330), (585, 430), color=RED, curve=0.6, label="订单→库存表"), at="直接改库存表")
s.add(Arrow((75, 330), (75, 430), color=RED, curve=-0.6), at="直接查订单表")
s.add(Emoji(330, 560, "🕸️", 64, float_amp=3), at="到处都是线")
s.say("解决办法是再纵切一刀，按业务划模块，模块之间只走公开接口。这就是下一节的模块化单体。")
for i, (n, col) in enumerate([("订单", AMBER), ("库存", TEAL), ("商品", BLUE)]):
    s.add(Panel(780 + i * 170, 380, 150, 360, n, col), at="纵切一刀")
    for j, lay in enumerate(["api", "service", "repo"]):
        s.add(Card(780 + i * 170, 270 + j * 100, 120, 64, lay, color=col, size=19), at="按业务划模块")
s.add(Text(950, 590, "模块之间只走公开接口", 22, GREEN), at="公开接口")

# ---------------------------------------------------------------- 11. 决策树
s = v.scene("什么时候选分层", "以及什么时候不够用")
s.say("怎么选？如果只是一次性的小脚本，别过度设计，随便写就行。")
s.tree({"q1": (640, 160, "一次性脚本或原型?", "q"),
        "x": (330, 290, "随便写，别过度设计", "n"),
        "q2": (900, 290, "业务能分成几块且会长大?", "q"),
        "l": (640, 430, "经典三层（本节）", "a"),
        "q3": (1060, 430, "某些模块规则特别复杂?", "q"),
        "mm": (850, 570, "模块化单体 + 三层", "a"),
        "h": (1140, 570, "模块化 + 六边形", "a")},
       [("q1", "x", "是"), ("q1", "q2", "否"), ("q2", "l", "否"), ("q2", "q3", "是"), ("q3", "mm", "否"),
        ("q3", "h", "是")],
       order=["q1", "x", "q2", "l", "q3", "mm", "h"],
       ats=["怎么选", "随便写", None, None, None, None, None], w=240, h=58, size=18)
s.say("如果业务不会长大，经典三层就够了。如果业务能分成几块并且会继续长大，就在三层之上加模块边界。")
s.say("某些模块的规则特别复杂、经常变，就在模块内部用六边形架构，这是二点四节的内容。")

# ---------------------------------------------------------------- 12. 工具 + 总结
s = v.scene("相关工具", "分层用到的框架")
s.say("分层用到的工具：Java用Spring MVC、Spring Data JPA或者MyBatis，DTO转换用MapStruct。")
tools = [("Spring MVC", "☕", GREEN, "表现层 @RestController"), ("Spring Data JPA", "🗃️", GREEN, "数据访问层"),
         ("MyBatis", "🐦", ORANGE, "手写 SQL 的数据访问"), ("MapStruct", "🔁", BLUE, "DTO 自动转换"),
         ("FastAPI · Pydantic", "🐍", TEAL, "表现层与参数校验"), ("SQLAlchemy", "⚗️", PURPLE, "Python 数据访问"),
         ("ArchUnit", "🧱", RED, "Java 分层规则测试"), ("import-linter", "🔍", AMBER, "Python 依赖契约")]
ats = ["Spring MVC", "Spring Data JPA", "MyBatis", "MapStruct", "FastAPI", "SQLAlchemy", "ArchUnit", "import-linter"]
for i, (n, ic, c, sub) in enumerate(tools):
    if i == 4:
        s.say("Python用FastAPI和Pydantic、SQLAlchemy。检查分层规则，用ArchUnit和import-linter。")
    x = 175 + (i % 4) * 310
    y = 200 + (i // 4) * 140
    s.add(Card(x, y, 285, 104, n, sub=sub, icon=ic, color=c, size=20), at=ats[i])
s.say("记住一句话：分层管的是横向的职责，它仍然是单体。业务边界，要靠下一节的模块化来守。")
s.add(Card(640, 540, 940, 80, "分层管职责 · 仍是单体 · 业务边界靠模块化", icon="🎯", color=TEAL, size=25),
      at="记住一句话")

if __name__ == "__main__":
    v.main("../ch02-02-layered.mp4")
