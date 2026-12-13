"""
第 3 章第 6 节视频：模块内部的分层（约 4 分钟）

预览：python ch03_06_module_layers.py --preview /tmp/ch3_p.png
生成：python ch03_06_module_layers.py ../ch03-06-module-layers.mp4
"""
from explainer import (AMBER, BLUE, GREEN, MUTED, ORANGE, PINK, PURPLE, RED, TEAL, Arrow, Bubble, Card, Code,
                       Counter, Flow, Mark, Panel, Pulse, Text, Video)


def Node(x, y, label, icon="", color=BLUE, w=170, h=140, sub="", size=24):
    """架构图节点：图标在上、名字在下。"""
    return Card(x, y, w, h, label, sub, icon, color, layout="col", size=size, icon_size=h * 0.32)


v = Video("第 3 章 · 模块级设计", "3.6 模块内部的分层", accent=TEAL, accent2=AMBER)

v.cover("模块内部的分层", "每一层放什么",
        "第三章第六节，模块内部的分层。一个请求进来，校验写在哪，事务加在哪，业务规则放在哪？这一节一次讲清楚。",
        ["🧑‍🍳", "📋", "🔒", "🗄️"])

# ---------------------------------------------------------------- 1. 比喻
s = v.scene("一张点菜单经过四双手", "服务员 · 厨师长 · 炒锅师傅 · 冷库")
ROLES = [("服务员", "web 层", "🧑‍💼", BLUE), ("厨师长", "应用层", "🧑‍🍳", AMBER),
         ("炒锅师傅", "领域层", "🔥", GREEN), ("冷库管理员", "基础设施层", "🗄️", PURPLE)]
nodes = []
s.say("客人点菜，先到服务员。服务员把话翻译成标准的点菜单，客人说来负一份，服务员当场就挡回去。")
for i, (n, sub, icon, c) in enumerate(ROLES):
    nodes.append(Node(190 + i * 300, 300, n, icon, c, w=220, h=150, sub=sub))
s.add(nodes[0], at="服务员")
s.add(Bubble(190, 470, "来负一份？不行", w=240, color=RED, icon="🙅", tail="up"), at="挡回去")
s.say("厨师长安排顺序，出了问题整单撤回。炒锅师傅脑子里有规矩，冷库管理员只管东西放在哪。")
s.add(nodes[1], at="厨师长")
s.add(Arrow(nodes[0], nodes[1], color=MUTED), at="厨师长")
s.add(Bubble(490, 470, "整单撤回", w=200, color=AMBER, icon="↩️", tail="up"), at="整单撤回")
s.add(nodes[2], at="炒锅师傅")
s.add(Arrow(nodes[1], nodes[2], color=MUTED), at="炒锅师傅")
s.add(Bubble(790, 470, "一锅最多五份", w=230, color=GREEN, icon="📏", tail="up"), at="有规矩")
s.add(nodes[3], at="冷库管理员")
s.add(Arrow(nodes[2], nodes[3], color=MUTED), at="冷库管理员")

# ---------------------------------------------------------------- 2. 痛点
s = v.scene("痛点：所有东西搅在一个方法里", "能跑，但一年后处处是坑")
s.say("很多项目里有这样的代码。Controller 上加事务，收一个 Map，校验、查库、扣库存全写在一起。")
code = s.add(Code(50, 125, 640, 490, """@PostMapping("/orders")
@Transactional
public Map<String, Object> place(@RequestBody Map body) {
    List<Map> items = (List<Map>) body.get("items");
    if (items == null || items.isEmpty())
        throw new RuntimeException("至少一件");
    long total = 0;
    for (var item : items) {
        int qty = (Integer) item.get("quantity");
        if (qty <= 0 || qty > 99)
            throw new RuntimeException("数量不对");
        var row = jdbc.queryForMap("SELECT ...");
        total += (Long) row.get("price_cents") * qty;
        jdbc.update("UPDATE product SET stock = ...");
    }
    if (total > 5_000_000)
        throw new RuntimeException("超过 5 万");
    smsClient.send(...);     // 远程调用也在事务里
}""", "java", "OrderController.java", size=15, type_speed=110), at="这样的代码")
PAINS = [("消息队列想复用，只能复制", "规则和 HTTP 绑死", "📋"), ("所有错误都是五百", "分不清谁的问题", "💥"),
         ("同款分两行，绕过 99", "没人守合并后的规则", "🕳️"), ("短信慢三秒，连接占三秒", "远程调用进了事务", "🐌")]
s.say("一年以后，消息队列想复用只能复制。所有错误都是五百。同款商品分两行下单就绕过了上限。短信接口一慢，数据库连接也被占住。")
for i, (t, sub, icon) in enumerate(PAINS):
    s.add(Card(990, 190 + i * 110, 500, 90, t, sub, icon, RED, size=21),
          at=["只能复制", "都是五百", "绕过了上限", "连接也被占住"][i])

# ---------------------------------------------------------------- 3. 四层
s = v.scene("四层各管什么", "「不该放」比「该放」更重要")
LAYERS = [("web", "路由 · DTO · 格式校验 · 状态码", "业务 if · SQL · 事务", BLUE),
          ("application", "一个用例一个方法 · 开事务 · 编排", "业务规则的判断", AMBER),
          ("domain", "实体 · 不变量 · 仓储接口", "框架注解 · HTTP · SQL", GREEN),
          ("infrastructure", "仓储实现 · SQL · 第三方客户端", "业务判断", PURPLE)]
s.say("把模块分成四层。web 层管 HTTP，应用层管编排和事务，领域层管规则，基础设施层管存取。")
for i, (name, ok, _, c) in enumerate(LAYERS):
    y = 200 + i * 105
    s.add(Card(200, y, 260, 80, name, "", "", c, size=24), at=["web", "应用层", "领域层", "基础设施层"][i])
    s.add(Text(390, y - 12, "放：" + ok, 21, c, align="left"), at=["管 HTTP", "管编排", "管规则", "管存取"][i])
s.say("更重要的是每一层不该放什么。Controller 里没有业务判断，领域层不认识数据库，这条线守住了，分层才有意义。")
for i, (_, _, bad, _) in enumerate(LAYERS):
    s.add(Text(390, 200 + i * 105 + 18, "不放：" + bad, 21, RED, align="left"), at="不该放什么")
s.add(Text(1080, 260, "依赖方向", 22, GREEN, bold=True), at="这条线")
s.add(Text(1080, 310, "web → application → domain", 19, MUTED), at="这条线")
s.add(Text(1080, 345, "infrastructure → domain", 19, MUTED), at="这条线")
s.add(Text(1080, 430, "仓储接口在 domain", 19, GREEN), at="守住了")
s.add(Text(1080, 465, "实现在 infrastructure", 19, PURPLE), at="守住了")

# ---------------------------------------------------------------- 4. 请求穿过四层
s = v.scene("一个下单请求怎么穿过四层", "每一层只做自己那一步")
P = [("客户端", "📱", MUTED), ("web", "🌐", BLUE), ("应用服务", "🧑‍🍳", AMBER), ("Order", "🧾", GREEN), ("仓储", "🗄️", PURPLE)]
pts = []
s.say("请求先到 web 层。注解校验格式，数量是零就直接返回四百，根本不进业务。")
for i, (n, icon, c) in enumerate(P):
    pts.append(Node(140 + i * 250, 300, n, icon, c, w=190, h=130))
s.add(pts[0], at="请求")
s.add(pts[1], at="web 层")
s.add(Arrow(pts[0], pts[1], color=MUTED), at="web 层")
s.add(Card(390, 480, 220, 70, "格式不对 → 400", "", "", RED, size=21), at="四百")
s.say("格式没问题，交给应用服务。它开事务，查商品，让订单对象自己加行，订单对象检查规则，不过就抛业务异常，变成四百二十二。")
s.add(pts[2], at="应用服务")
s.add(Arrow(pts[1], pts[2], color=MUTED), at="应用服务")
s.add(Card(640, 480, 220, 70, "开事务 · 编排", "", "", AMBER, size=21), at="开事务")
s.add(pts[3], at="订单对象")
s.add(Arrow(pts[2], pts[3], color=MUTED, label="addLine"), at="自己加行")
s.add(Card(890, 480, 220, 70, "规则不过 → 422", "", "", RED, size=21), at="四百二十二")
s.say("规则都通过了，才让仓储扣库存、写订单。最后事务提交，web 层把订单翻译成响应。")
s.add(pts[4], at="仓储")
s.add(Arrow(pts[2], pts[4], color=MUTED, curve=-0.35, label="扣库存 · 保存"), at="扣库存")
s.add(Card(1140, 480, 220, 70, "只管怎么存", "", "", PURPLE, size=21), at="写订单")
s.add(Flow([(140, 300), (390, 300), (640, 300), (890, 300)], color=GREEN, count=4), at="事务提交")

# ---------------------------------------------------------------- 5. DTO
s = v.scene("DTO：到底要几个类", "接口契约和内部模型分开")
s.say("一个下单接口，示例里有四个类。请求 DTO 描述接口收什么，命令对象描述用例要什么，订单是业务规则，响应 DTO 决定前端看到什么。")
D = [("PlaceOrderRequest", "web · 收什么 JSON", "📥", BLUE), ("PlaceOrderCommand", "应用层 · 和协议无关", "📨", AMBER),
     ("Order", "领域层 · 规则和状态", "🧾", GREEN), ("OrderResponse", "web · 前端看到什么", "📤", BLUE)]
dc = []
for i, (n, sub, icon, c) in enumerate(D):
    dc.append(s.add(Card(330 + (i % 2) * 620, 220 + (i // 2) * 150, 500, 100, n, sub, icon, c, size=23),
                    at=["请求 DTO", "命令对象", "订单是", "响应 DTO"][i]))
s.say("为什么不直接把订单返回给前端？字段一改名，接口就坏了，还可能把成本价这种内部字段漏出去。")
s.add(Bubble(640, 530, "直接返回 Order：字段改名 = 接口破坏", w=560, color=RED, icon="⚠️", tail=None), at="直接把订单")
s.add(Pulse(dc[3], RED), at="接口就坏了")
s.say("命令对象可以先省。等到消息队列、定时任务也要下单，再把它加上。")
s.add(Pulse(dc[1], AMBER), at="可以先省")

# ---------------------------------------------------------------- 6. 两种校验
s = v.scene("两种校验，两个位置", "格式 → DTO → 400 ｜ 业务 → 领域 → 422")
s.say("校验分两种。格式校验只看单个字段，非空、范围、长度，写在 DTO 注解上，失败返回四百。")
s.add(Panel(340, 355, 540, 360, "格式校验 · DTO", BLUE), at="格式校验")
s.add(Text(340, 260, "@Min(1)  @Max(99)  @NotBlank", 21, BLUE, mono=True), at="DTO 注解")
s.add(Card(340, 330, 380, 64, "PEN × 60", "", "", BLUE, size=22), at="单个字段")
s.add(Card(340, 410, 380, 64, "PEN × 60", "", "", BLUE, size=22), at="单个字段")
s.say("看这个请求，两行都是笔，每行六十件。每一行都合法，格式校验全部通过。")
s.add(Mark(570, 330, True, 34), at="每一行都合法")
s.add(Mark(570, 410, True, 34), at="全部通过")
s.say("可是合并起来是一百二十件，超过上限。这只有订单对象知道，它挡下来，返回四百二十二，库存一件没动。")
s.add(Panel(940, 355, 540, 360, "业务校验 · Order", GREEN), at="订单对象")
merged = s.add(Card(940, 330, 380, 80, "PEN × 120", "合并后", "", RED, size=24), at="一百二十件")
s.add(Arrow((560, 370), merged, color=MUTED, label="合并"), at="合并起来")
s.add(Mark(1180, 330, False, 40), at="挡下来")
s.add(Text(940, 470, "422 LINE_QUANTITY_LIMIT", 22, RED, bold=True, mono=True), at="四百二十二")
s.say("两处都检查数量，不算重复。DTO 保护接口，领域对象保护自己，不管从哪个入口进来都守得住。")
s.add(Bubble(640, 592, "DTO 保护接口 · Order 保护自己", w=520, color=TEAL, icon="🛡️", tail=None), at="不算重复")

# ---------------------------------------------------------------- 7. 事务边界
s = v.scene("事务边界 = 用例边界", "放在应用服务的 public 方法上")
s.say("事务加在哪一层？放在 Controller 太宽，把序列化也包进去了。放在仓储太窄，每条语句各自提交。")
s.add(Card(330, 210, 460, 80, "Controller", "太宽：序列化也在事务里", "↔️", ORANGE, size=23), at="Controller")
s.add(Card(330, 410, 460, 80, "仓储", "太窄：每条语句各自提交", "🤏", ORANGE, size=23), at="仓储")
s.say("放在应用服务刚好，一次用例就是一次要么全成要么全不成。")
app = s.add(Card(330, 310, 460, 80, "应用服务", "刚好：一个用例一个事务", "🎯", GREEN, size=23), at="应用服务")
s.add(Pulse(app, GREEN), at="刚好")
s.say("测试这样验证：先扣两支笔，成功了；再扣五个马克杯，库存只有一个，失败。事务回滚，笔的库存从九十八回到一百。")
s.add(Card(950, 210, 380, 70, "笔 扣 2 件", "", "✏️", BLUE, size=23), at="两支笔")
s.add(Mark(1180, 210, True, 34), at="成功了")
s.add(Card(950, 310, 380, 70, "马克杯 扣 5 件（库存 1）", "", "☕", BLUE, size=23), at="马克杯")
s.add(Mark(1180, 310, False, 34), at="失败")
s.add(Text(950, 410, "笔的库存", 22, MUTED), at="事务回滚")
s.add(Counter(950, 470, 98, 100, "{:.0f}", size=56, color=GREEN, duration=1.5), at="回到一百")

# ---------------------------------------------------------------- 8. 坑
s = v.scene("事务注解静悄悄失效的四种情况", "关键用例一定要写回滚测试")
s.say("小心，加了事务注解不等于生效。Spring 的事务靠代理，同一个类里用 this 调自己的方法，不经过代理，注解就没用了。")
code = s.add(Code(50, 140, 640, 330, """@Service
public class SelfInvocationOrderService {

    public void deductAll(Map<String, Integer> items) {
        this.doDeduct(items);   // 自调用：绕过代理
    }

    @Transactional
    public void doDeduct(Map<String, Integer> items) {
        ...
    }
}""", "java", "SelfInvocationOrderService.java", size=17, type_speed=100), at="事务注解")
s.focus(code, [4, 5], at="this")
s.add(Card(370, 540, 400, 70, "失败后笔的库存停在 98", "", "😱", RED, size=22), at="没用了")
s.say("另外三种：加在私有方法上，抛受检异常，自己把异常吞掉。")
for i, (t, at) in enumerate([("加在 private 方法上", "私有方法"), ("抛受检异常，默认不回滚", "受检异常"),
                             ("try catch 把异常吞了", "吞掉")]):
    s.add(Card(1000, 200 + i * 100, 470, 76, t, "", "⚠️", AMBER, size=21), at=at)
s.say("还有，短信和物流通知不要放进事务，等事务提交以后再发。")
s.add(Card(1000, 520, 470, 76, "远程调用：提交以后再发", "", "📮", TEAL, size=21), at="提交以后")

# ---------------------------------------------------------------- 9. 贫血 vs 充血
s = v.scene("贫血 vs 充血：同一个需求写两遍", "对外行为一样，差别在规则有没有家")
s.say("同一个需求用贫血模型再写一遍。订单只有 get 和 set，规则全塞进一个七十行的 Service 方法。两个入口结果完全一样。")
s.add(Node(330, 260, "AnemicOrder", "👜", MUTED, w=260, h=130, sub="只有 getter / setter"), at="贫血模型")
s.add(Counter(330, 400, 10, 70, "Service {:.0f} 行", size=36, color=ORANGE, duration=1.5), at="七十行")
s.add(Node(950, 260, "Order", "🧾", GREEN, w=260, h=130, sub="addLine · place"), at="两个入口")
s.add(Text(950, 400, "应用服务十几行", 30, GREEN, bold=True), at="完全一样")
s.say("差别在别处。贫血版谁都能把总额改成负数，充血版没有这个方法。贫血版测规则要启动整个应用，充血版直接新建一个对象就能测。")
rows = [("总额不能被随手改掉", False, True, "改成负数"), ("规则能脱离框架单独测", False, True, "启动整个应用")]
for i, (t, a_ok, b_ok, at) in enumerate(rows):
    y = 490 + i * 62
    s.add(Text(640, y, t, 22, MUTED), at=at)
    s.add(Mark(330, y, a_ok, 32), at=at)
    s.add(Mark(950, y, b_ok, 32), at=at)

# ---------------------------------------------------------------- 10. 什么时候贫血就够
s = v.scene("什么时候贫血就够了", "问题不是贫血，是规则没有固定的家")
s.say("贫血模型不是反模式。纯增删改查，只有一个入口，报表查询，很快就下线的活动，用贫血加一个薄 Service 就够了。")
s.bullets(80, 210, [("✅", "纯增删改查的后台"), ("✅", "只有一个入口，规则很少"), ("✅", "报表、查询、导出"), ("✅", "很快就下线的活动")],
          ats=["增删改查", "一个入口", "报表查询", "下线的活动"], size=24, gap=62, max_w=500)
s.add(Text(330, 150, "贫血就够", 28, GREEN, bold=True), at="不是反模式")
s.say("出现这些信号再收进对象：同一条规则出现在两个 Service 里，线上漏检查，一个方法全是 if，测一条规则要启动整个应用。")
s.add(Text(950, 150, "该收进对象了", 28, ORANGE, bold=True), at="这些信号")
s.bullets(700, 210, [("🔁", "同一条规则出现两次"), ("🐛", "线上漏检查的 bug"), ("📜", "一百多行全是 if"), ("🐢", "测规则要启动应用")],
          ats=["两个 Service", "漏检查", "全是 if", "测一条规则"], size=24, gap=62, max_w=520)

# ---------------------------------------------------------------- 11. 总结
s = v.scene("一句话总结", "每一层不该放的东西，真的没放")
s.say("最后记住五句话。四层各管一件事。请求和响应要有自己的 DTO。格式校验放 DTO，业务规则放领域对象。")
for i, (t, sub, icon, c) in enumerate([("四层各管一件事", "web · 应用 · 领域 · 基础设施", "🧱", BLUE),
                                       ("Request / Response 分开", "接口契约和内部模型解耦", "📦", BLUE),
                                       ("格式 400 · 业务 422", "两种校验两个位置", "🛡️", GREEN)]):
    s.add(Card(330 + (i % 2) * 620, 200 + (i // 2) * 120, 540, 96, t, sub, icon, c, size=23),
          at=["四层", "DTO", "格式校验"][i])
s.say("事务放在应用服务，并且写测试证明它真的回滚。规则多、入口多时，把规则收进对象；增删改查，贫血就够。")
s.add(Card(950, 320, 540, 96, "事务在应用服务", "写回滚测试证明它生效", "🔒", AMBER, size=23), at="事务")
s.add(Card(640, 460, 700, 96, "规则多入口多 → 充血；增删改查 → 贫血", "", "⚖️", TEAL, size=23), at="规则多")
s.say("下一节，我们把这一章收拢成一棵模块级的决策树。")
s.add(Text(640, 580, "下一节：3.7 模块级决策树", 24, MUTED), at="决策树")

if __name__ == "__main__":
    v.main("../ch03-06-module-layers.mp4")
