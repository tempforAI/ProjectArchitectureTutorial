"""
第 3 章第 3 节视频：八个高频设计模式（约 5.5 分钟）

预览：python ch03_03_design_patterns.py --preview /tmp/ch3_p.png
生成：python ch03_03_design_patterns.py ../ch03-03-design-patterns.mp4
"""
from explainer import (AMBER, BLUE, GREEN, MUTED, ORANGE, PINK, PURPLE, RED, TEAL, Arrow, Bubble, Card, Code,
                       Emoji, Flow, Mark, Panel, Pulse, Text, Video)


def Node(x, y, label, icon="", color=BLUE, w=170, h=140, sub="", size=24):
    """架构图节点：图标在上、名字在下。图标缩小一点，避免压住文字。"""
    return Card(x, y, w, h, label, sub, icon, color, layout="col", size=size, icon_size=h * 0.32)


v = Video("第 3 章 · 模块级设计", "3.3 八个高频设计模式", accent=ORANGE, accent2=TEAL)

v.cover("八个高频设计模式", "全部用电商场景讲",
        "第三章第三节，八个高频设计模式。原则告诉你好代码长什么样，模式告诉你遇到某类问题时，前人验证过的固定招式。",
        ["🧩", "🛒", "💳", "📦"])

PATTERNS = [("策略", "支付方式选择", "💳", BLUE), ("工厂", "创建支付客户端", "🏭", TEAL),
            ("模板方法", "报表导出", "📋", PURPLE), ("观察者", "下单后通知", "📣", GREEN),
            ("责任链", "下单校验", "⛓️", AMBER), ("状态机", "订单状态流转", "🚦", PINK),
            ("装饰器", "优惠叠加", "🎁", ORANGE), ("适配器", "接入第三方物流", "🔌", RED)]

# ---------------------------------------------------------------- 0. 总览
s = v.scene("八个招式，八个电商场景", "每个都讲：痛点、做法、用过头的代价")
s.say("厨房里有很多大家都懂的固定做法，比如备几种锅底、出餐前过几道关。设计模式就是代码里的固定做法，有名字，一说就懂。")
for i, (name, scene, icon, c) in enumerate(PATTERNS):
    x, y = 200 + (i % 4) * 295, 230 + (i // 4) * 190
    s.add(Card(x, y, 260, 150, name, scene, icon, c, layout="col", size=26, sub_size=20, icon_size=46),
          at=0.15 + i * 0.09)
s.say("每个模式我们都问三件事：解决什么痛点，怎么做，用过头会怎样。")
s.add(Bubble(640, 580, "模式用错了，比不用还糟", w=420, color=AMBER, icon="⚠️", tail=None), at="用过头")

# ---------------------------------------------------------------- 1. 策略
s = v.scene("策略：同一件事，多种做法", "支付方式选择")
s.say("火锅店备了清汤、麻辣、番茄三种锅底，服务员只问您要哪种。加一种菌汤，点单流程完全不变。")
for i, (e, n) in enumerate([("🥣", "清汤"), ("🌶️", "麻辣"), ("🍅", "番茄")]):
    s.add(Emoji(110, 210 + i * 120, e, 70, float_amp=2), at=n)
    s.add(Text(210, 210 + i * 120, n, 24, MUTED), at=n)
s.add(Emoji(110, 570, "🍄", 60, float_amp=3), at="菌汤")
s.add(Text(210, 570, "菌汤（新增）", 24, GREEN, bold=True), at="菌汤")
s.say("收银台也一样。支付宝、微信、分期，每种都是一个策略，实现同一个接口。收银台只负责按名字挑一个。")
ck = s.add(Node(640, 200, "Checkout", "🧾", TEAL, w=240, h=120, sub="按名字挑策略"), at="收银台")
strat = []
for i, (n, e, c) in enumerate([("支付宝", "🔵", BLUE), ("微信", "💚", GREEN), ("分期 12 期", "📆", PURPLE)]):
    nd = s.add(Node(430 + i * 210, 440, n, e, c, w=190, h=110), at=["支付宝", "微信", "分期"][i])
    strat.append(nd)
    s.add(Arrow(ck, nd, color=MUTED, dashed=True), at=["支付宝", "微信", "分期"][i])
s.add(Pulse(strat[2], PURPLE, duration=2.5), at="挑一个")
s.say("但只有两种支付方式、一年不变的话，一个 if 就够了。在 Spring 里，注入一个接口的 Map，就是现成的策略。")
s.add(Card(1080, 220, 300, 90, "两种做法？", "if-else 更清楚", "🤏", AMBER, size=22), at="一个 if")
s.add(Card(1080, 360, 300, 90, "Spring 现成写法", "注入 Map<String, 接口>", "🌱", GREEN, size=22), at="Map")

# ---------------------------------------------------------------- 2. 工厂
s = v.scene("工厂：把「怎么造出来」集中到一处", "创建支付客户端")
s.say("后厨的高汤交给汤房统一熬。你只说来一份鸡汤，用哪只鸡、熬几个小时，汤房说了算。")
s.add(Emoji(150, 300, "🍲", 100, float_amp=3), at="高汤")
s.add(Text(150, 410, "汤房", 26, TEAL, bold=True), at="汤房")
s.say("支付宝客户端要密钥、要网关，沙箱和生产地址还不一样。工厂把这些细节收在一处，调用方只说要哪个渠道。")
caller = s.add(Node(430, 330, "调用方", "🙋", BLUE, w=190, h=120, sub="只说渠道名"), at="调用方")
fac = s.add(Node(720, 330, "工厂", "🏭", TEAL, w=200, h=130, sub="名字 → 创建函数"), at="工厂")
s.add(Arrow(caller, fac, color=BLUE, label="ALIPAY"), at="要哪个渠道")
p1 = s.add(Card(1060, 230, 320, 80, "沙箱网关", "开发环境", "🧪", AMBER, size=22), at="沙箱")
p2 = s.add(Card(1060, 430, 320, 80, "生产网关", "生产环境", "🚀", GREEN, size=22), at="生产")
s.add(Arrow(fac, p1, color=AMBER), at="沙箱")
s.add(Arrow(fac, p2, color=GREEN), at="生产")
s.say("不过在 Spring 项目里，容器本身就是一个大工厂。只有创建要依赖运行时参数时，才值得手写工厂。")
s.add(Bubble(640, 580, "Spring 容器 = 大工厂，大多数时候写个 @Bean 就够", w=640, color=AMBER, icon="🌱", tail=None),
      at="大工厂")

# ---------------------------------------------------------------- 3. 模板方法
s = v.scene("模板方法：流程固定，子类只填空", "报表导出")
s.say("所有炒菜都是热锅、下油、爆香、下料、调味、出锅。厨师长把流程贴在墙上，每道菜只填几个空。")
steps = [("查数据", True), ("过滤", False), ("写表头", True), ("逐行写", True), ("写汇总", False)]
for i, (n, must) in enumerate(steps):
    c = BLUE if must else AMBER
    s.add(Card(170 + i * 235, 230, 200, 90, n, "必填" if must else "钩子：可选", "", c, layout="col",
               size=24, sub_size=18), at=0.1 + i * 0.15)
s.add(Text(640, 320, "export() 骨架是 final 的，子类改不了顺序", 24, MUTED), at="贴在墙上")
s.say("导出报表也一样。父类固定导出流程，销售日报只填数据从哪来、每行怎么写，再用钩子过滤掉零销量。")
s.add(Card(380, 430, 400, 90, "销售日报 CSV", "填 3 个空 + 覆盖 2 个钩子", "📈", GREEN, size=22), at="销售日报")
s.add(Card(900, 430, 400, 90, "库存预警 Markdown", "只填 3 个空", "📦", GREEN, size=22), at="零销量")
s.say("你天天用的 JDBC Template 就是它：连接、执行、关闭全包了，你只传一个把每行变成对象的函数。代价是继承耦合紧，层次深了很难改。")
s.add(Card(380, 570, 400, 80, "JdbcTemplate", "你只传 RowMapper", "🌱", TEAL, size=22), at="JDBC Template")
s.add(Card(900, 570, 400, 80, "继承层次一深", "改顶层，几十个子类跟着变", "⚠️", RED, size=22), at="层次深")

# ---------------------------------------------------------------- 4. 观察者
s = v.scene("观察者：发生了一件事，关心的人自己听", "下单后通知")
s.say("服务员把单子往出单口一放，喊一声三号桌下单了。切配、炒锅、面点各自听自己的部分。")
s.add(Emoji(120, 330, "📣", 90, float_amp=4), at="喊一声")
kitchen = [s.add(Card(560, 200 + i * 130, 260, 90, n, "听到自己那份", e, GREEN, size=22), at=n)
           for i, (n, e) in enumerate([("切配", "🔪"), ("炒锅", "🔥"), ("面点", "🥟")])]
s.say("下单服务只发布一个事件：订单已创建。短信、积分、仓库、推荐各自订阅，下单代码一行都不用改。")
for k in kitchen:
    s.hide(k, at="下单服务")
svc = s.add(Node(330, 330, "下单服务", "🛒", BLUE, w=200, h=130, sub="只发布事件"), at="下单服务")
bus = s.add(Node(620, 330, "事件总线", "📬", TEAL, w=200, h=130, sub="OrderPlaced"), at="订单已创建")
a0 = s.add(Arrow(svc, bus, color=BLUE), at="订单已创建")
s.add(Flow(a0, color=BLUE, icon="✉️", count=1, speed=0.5), at="订单已创建")
subs = []
for i, (n, e) in enumerate([("短信", "📱"), ("积分", "🎁"), ("仓库", "📦"), ("推荐", "✨")]):
    nd = s.add(Card(1000, 170 + i * 105, 240, 80, n, "", e, GREEN, size=22), at=["短信", "积分", "仓库", "推荐"][i])
    subs.append(nd)
    s.add(Arrow(bus, nd, color=GREEN), at=["短信", "积分", "仓库", "推荐"][i])
s.say("仓库系统超时了，也只记一笔稍后重试，订单照样成功。")
s.add(Mark(1160, 380, False, 40), at="超时")
s.add(Mark(330, 470, True, 50), at="订单照样成功")
s.say("但要问一句：这件事失败了，下单要不要跟着失败？扣库存要，就不能做成事件。Spring 还有一个注解，能等事务提交以后再通知。")
s.add(Bubble(470, 580, "失败了，主流程要跟着失败吗？", w=480, color=AMBER, icon="🤔", tail=None), at="要不要跟着失败")
s.add(Card(1000, 590, 400, 70, "@TransactionalEventListener", "", "🌱", TEAL, size=20), at="事务提交以后")

# ---------------------------------------------------------------- 5. 责任链
s = v.scene("责任链：一串检查，任何一环都能拦下", "下单校验")
s.say("出餐前过三关：配菜看分量，厨师长尝味道，传菜看摆盘。任何一关不过，直接退回。")
s.add(Emoji(640, 200, "🍽️", 80, float_amp=3), at="出餐前")
for i, (n, e) in enumerate([("配菜", "⚖️"), ("厨师长", "👅"), ("传菜", "👀")]):
    s.add(Card(340 + i * 300, 560, 240, 80, n, "", e, MUTED, size=22), at=n)
s.say("下单也一样：参数、黑名单、库存、限购排成一条链。黑名单用户在第二关就被拦下，后面的库存查询根本不会执行。")
chain_n = []
for i, (n, e) in enumerate([("参数", "📝"), ("黑名单", "🚫"), ("库存", "📦"), ("限购", "✋")]):
    nd = s.add(Node(190 + i * 300, 380, n, e, AMBER, w=190, h=120), at=["参数", "黑名单", "库存", "限购"][i])
    chain_n.append(nd)
    if i:
        s.add(Arrow(chain_n[i - 1], nd, color=MUTED), at=["参数", "黑名单", "库存", "限购"][i])
s.add(Pulse(chain_n[1], RED, duration=3), at="第二关")
s.add(Mark(490, 510, False, 46), at="拦下")
s.add(Text(940, 510, "根本不会执行", 22, MUTED), at="根本不会")
s.say("便宜的检查放前面。双十一临时加一道限流，插进链里就行。Java 的过滤器和 Spring Security，都是这条链。")
s.add(Card(640, 590, 520, 76, "Servlet Filter · Spring Security", "chain.doFilter 交给下一个", "🌱", TEAL, size=21),
      at="过滤器")

# ---------------------------------------------------------------- 6. 状态机
s = v.scene("状态机：合法的变化写成一张表", "订单状态流转")
s.say("订单有待付款、已付款、已发货、已完成、已取消。规则散在十几个 if 里，就会出现已取消的订单被发货了。")
STATES = [("c", 160, 220, "待付款", BLUE), ("p", 480, 220, "已付款", TEAL), ("s", 800, 220, "已发货", PURPLE),
          ("d", 1120, 220, "已完成", GREEN), ("x", 480, 440, "已取消", MUTED)]
st = {}
for key, x, y, n, c in STATES:
    st[key] = s.add(Card(x, y, 190, 70, n, "", "", c, size=24), at=n)
s.say("做法是写一张表：什么状态，遇到什么事件，变成什么状态，顺带做什么。查不到就拒绝。")
s.add(Arrow(st["c"], st["p"], color=TEAL, label="付款"), at="什么事件")
s.add(Arrow(st["p"], st["s"], color=PURPLE, label="发货"), at="变成什么状态")
s.add(Arrow(st["s"], st["d"], color=GREEN, label="确认收货"), at="变成什么状态")
s.add(Arrow(st["c"], st["x"], color=MUTED, label="取消"), at="顺带做什么")
s.add(Arrow(st["p"], st["x"], color=MUTED, label="取消·退款"), at="顺带做什么")
bad = s.add(Arrow(st["x"], st["s"], color=RED, label="发货？", dashed=True), at="查不到")
s.add(Mark(800, 440, False, 50), at="拒绝")
s.say("这张表产品经理也能看懂，前端按钮也能直接用它决定显示什么。注意状态机不管并发，数据库还要乐观锁兜底。")
s.add(Card(330, 590, 420, 76, "产品看得懂，按钮跟着表走", "", "👀", GREEN, size=22), at="产品经理")
s.add(Card(950, 590, 420, 76, "并发靠乐观锁兜底", "", "🔒", AMBER, size=22), at="乐观锁")

# ---------------------------------------------------------------- 7. 装饰器
s = v.scene("装饰器：一层层包装，每层再加工", "优惠叠加")
s.say("一碗素面是底，加蛋是一层，加牛肉又一层，浇辣油再一层。每层只管在已经做好的那碗上加点东西。")
s.add(Emoji(130, 300, "🍜", 100, float_amp=3), at="素面")
for i, (n, e) in enumerate([("加蛋", "🍳"), ("加牛肉", "🥩"), ("浇辣油", "🌶️")]):
    s.add(Emoji(130, 420 + i * 80, e, 54, float_amp=2), at=n)
s.say("优惠也一样。原价三百二，包一层满减变成二百八，再包会员九五折，最后用十元券，二百五十六元。")
layers = [(640, 360, 700, 440, "券 10 元 → 256 元", ORANGE), (640, 375, 580, 340, "会员 95 折 → 266 元", PURPLE),
          (640, 390, 460, 240, "满 300 减 40 → 280 元", TEAL), (640, 405, 340, 140, "原价 320 元", BLUE)]
for i, (x, y, w, h, t, c) in enumerate(reversed(layers)):
    s.add(Panel(x, y, w, h, t, c, title_size=20), at=["原价", "满减", "会员", "十元券"][i])
s.say("可是换个顺序，先用券、再打折，就不满三百了，满减直接失效，用户多付将近四十元。所以顺序必须由业务规则定死。")
s.add(Card(1120, 300, 250, 100, "换个顺序", "294.5 元", "😱", RED, size=22), at="换个顺序")
s.add(Bubble(1120, 450, "顺序就是钱", w=200, color=RED, tail=None), at="定死")

# ---------------------------------------------------------------- 8. Python @
s = v.scene("Python 的 @ 语法，是装饰器模式吗？", "思想相同，用途不同")
s.say("Python 的艾特语法，写在函数上，等于用一个新函数把原函数包起来。思想和装饰器模式一样。")
code = s.add(Code(50, 130, 640, 420, """def timed(fn):
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        start = time.perf_counter()
        try:
            return fn(*args, **kwargs)
        finally:
            wrapper.last_ms = ...
    return wrapper

@timed                     # 等于 checkout = timed(checkout)
def checkout_price(calc):
    return calc.price()

@functools.lru_cache       # 标准库：加缓存
def shipping_fee(city): ...""", "python", "decorator.py", size=17, type_speed=90), at="艾特语法")
s.focus(code, [10, 11, 12], at="包起来")
s.say("区别在用途。艾特语法写死在定义处，多用来做计时、缓存、日志这种和业务无关的事；装饰器模式在运行时，根据订单动态决定包几层。")
s.add(Card(990, 210, 480, 110, "@ 语法", "定义时写死 · 计时 缓存 日志", "🐍", BLUE, size=24), at="写死在定义处")
s.add(Card(990, 370, 480, 110, "装饰器模式", "运行时组合 · 优惠叠加", "🎁", ORANGE, size=24), at="动态决定")
s.add(Text(990, 520, "Java 里对应 @ 用途的是 Spring AOP", 22, MUTED), at="包几层")

# ---------------------------------------------------------------- 9. 适配器
s = v.scene("适配器：给别人的接口做个转接头", "接入第三方物流")
s.say("新买的进口锅放不上灶台，你不会去改灶台，而是垫一个转接圈。")
s.add(Emoji(140, 320, "🍳", 90, float_amp=3), at="进口锅")
s.add(Text(140, 430, "垫个转接圈", 24, TEAL, bold=True), at="转接圈")
s.say("业务只认我们自己的发货接口。顺丰要千克、返回嵌套结构；京东要克、失败返回错误码。各写一个适配器，把对方翻译成我们的样子。")
our = s.add(Card(700, 190, 460, 90, "ShippingProvider", "业务只认这个", "📐", GREEN, size=24), at="自己的发货接口")
sfa = s.add(Node(480, 370, "顺丰适配器", "🔌", TEAL, w=220, h=110, sub="克 → 千克"), at="千克")
jda = s.add(Node(920, 370, "京东适配器", "🔌", TEAL, w=220, h=110, sub="错误码 → 异常"), at="错误码")
s.add(Arrow(sfa, our, color=TEAL, dashed=True), at="千克")
s.add(Arrow(jda, our, color=TEAL, dashed=True), at="错误码")
sf = s.add(Card(480, 550, 220, 70, "顺丰 SDK", "", "📮", MUTED, size=20), at="翻译")
jd = s.add(Card(920, 550, 220, 70, "京东 SDK", "", "📮", MUTED, size=20), at="翻译")
s.add(Arrow(sfa, sf, color=MUTED), at="翻译")
s.add(Arrow(jda, jd, color=MUTED), at="翻译")
s.say("适配器只做翻译，不做决策。Spring 的 Handler Adapter，就是一个现成的适配器。")
s.add(Bubble(700, 470, "只翻译，不决策", w=230, color=AMBER, icon="⚠️", tail=None), at="不做决策")

# ---------------------------------------------------------------- 10. 容易混淆
s = v.scene("容易混的几对", "看关键区别")
s.say("几个模式长得很像。策略由调用方挑，状态机由对象自己按事件切换。观察者每个人都会收到，责任链任何一环都能拦下。")
s.table(80, 140, [240, 840], ["这两个", "关键区别"], [
    ["策略 / 状态机", "策略由调用方挑；状态机按事件自己切换，切换有规则"],
    ["观察者 / 责任链", "观察者人人都收到；责任链任何一环都能拦下"],
    ["装饰器 / 适配器", "装饰器接口不变、加功能；适配器换接口、不加功能"],
    ["策略 / 模板方法", "策略靠组合换整个算法；模板方法靠继承换其中几步"],
], ats=["策略由调用方挑", "观察者每个人", "长得很像", "长得很像"], row_h=72, size=22)
s.say("装饰器接口不变、加功能，适配器换接口、不加功能。最后记住，名字里别带模式名，用业务名就好。")
s.add(Card(640, 560, 640, 80, "PaymentStrategyFactoryImpl → Checkout", "名字说业务，不说模式", "🏷️", AMBER, size=22),
      at="业务名")

# ---------------------------------------------------------------- 11. 总结
s = v.scene("一句话总结", "痛点真实存在，再用模式")
s.say("策略管多种做法，工厂管怎么创建，模板方法管流程雷同，观察者管附带动作。")
SUM_AT = ["策略", "工厂", "模板方法", "观察者", "责任链", "状态机", "装饰器", "适配器"]


def summary_card(i):
    name, scene, icon, c = PATTERNS[i]
    x, y = 200 + (i % 4) * 295, 220 + (i // 4) * 150
    return Card(x, y, 260, 120, name, "", icon, c, layout="col", size=26, icon_size=40)


for i in range(4):
    s.add(summary_card(i), at=SUM_AT[i])
s.say("责任链管一串检查，状态机管状态变化，装饰器管规则叠加，适配器管外部接口。判断标准永远是：痛点是不是已经真实发生了。下一节，我们讲什么时候 if-else 就够了。")
for i in range(4, 8):
    s.add(summary_card(i), at=SUM_AT[i])
sumcard = s.add(Card(640, 540, 640, 86, "痛点已经发生了吗？", "没发生，就先写简单的", "🎯", TEAL, size=26), at="判断标准")
s.add(Pulse(sumcard, TEAL, duration=3), at="下一节")

if __name__ == "__main__":
    v.main("../ch03-03-design-patterns.mp4")
