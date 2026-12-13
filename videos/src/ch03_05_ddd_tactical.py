"""
第 3 章第 5 节视频：DDD 战术设计（约 4.5 分钟）

预览：python ch03_05_ddd_tactical.py --preview /tmp/ch3_p.png
生成：python ch03_05_ddd_tactical.py ../ch03-05-ddd-tactical.mp4
"""
from explainer import (AMBER, BLUE, GREEN, MUTED, ORANGE, PINK, PURPLE, RED, TEAL, Arrow, Bubble, Card, Code,
                       Emoji, Flow, Mark, Panel, Pulse, Text, Video)


def Node(x, y, label, icon="", color=BLUE, w=170, h=140, sub="", size=24):
    """架构图节点：图标在上、名字在下。图标缩小一点，避免压住文字。"""
    return Card(x, y, w, h, label, sub, icon, color, layout="col", size=size, icon_size=h * 0.32)


v = Video("第 3 章 · 模块级设计", "3.5 DDD 战术设计", accent=GREEN, accent2=PURPLE)

v.cover("DDD 战术设计", "用一个订单聚合讲透",
        "第三章第五节，DDD 战术设计。核心只有一句话：让对象自己守住自己的规则。我们用一个订单聚合，把这些积木全部串起来。",
        ["🧾", "💰", "🛡️", "📣"])

# ---------------------------------------------------------------- 1. 比喻
s = v.scene("一桌客人的点菜单", "七块积木，对应厨房里的七样东西")
PAIRS = [("钞票", "值对象", "💴", AMBER), ("单子上的一行", "实体", "📝", BLUE), ("整张点菜单", "聚合根", "🧾", GREEN),
         ("三号桌结账了", "领域事件", "📣", PINK), ("算会员折扣", "领域服务", "🧮", PURPLE),
         ("单据柜", "仓储", "🗄️", TEAL), ("前台流程", "应用服务", "🧑‍💼", ORANGE)]


def pair(i):
    name, term, icon, c = PAIRS[i]
    x = 340 if i < 4 else 940
    y = 200 + (i if i < 4 else i - 4) * 112
    return Card(x, y, 500, 88, f"{name}  →  {term}", "", icon, c, size=24)


s.say("想想一桌客人的点菜单。钞票只看面值，是值对象。单子上的每一行能改数量，是实体。")
s.add(pair(0), at="钞票")
s.add(pair(1), at="每一行")
s.say("加菜退菜都要通过整张单子，它是聚合根。喊一声三号桌结账了，是领域事件。")
s.add(pair(2), at="整张单子")
s.add(pair(3), at="结账了")
s.say("会员折扣由收银台专门算，是领域服务。单据柜是仓储，前台按流程办事，是应用服务。")
s.add(pair(4), at="会员折扣")
s.add(pair(5), at="单据柜")
s.add(pair(6), at="前台")

# ---------------------------------------------------------------- 2. 痛点
s = v.scene("没有聚合的订单：规则谁都能绕过", "贫血模型的典型事故")
s.say("大多数项目一开始，订单只是一个装数据的袋子，全是 get 和 set，规则散在各个服务里。")
bag = s.add(Node(640, 330, "Order", "👜", MUTED, w=240, h=150, sub="只有 getter / setter"), at="装数据的袋子")
svcs = [("购物车服务", 220, 200), ("优惠服务", 220, 460), ("赠品服务", 1060, 200), ("后台服务", 1060, 460)]
for i, (n, x, y) in enumerate(svcs):
    c = s.add(Card(x, y, 260, 80, n, "set…", "⚙️", BLUE, size=22), at="各个服务")
    s.add(Arrow(c, bag, color=RED if i >= 2 else MUTED), at="各个服务")
s.say("购物车服务检查了已支付不能加商品，赠品服务忘了检查，已支付的订单被塞进一个赠品，账就对不上了。")
s.add(Mark(380, 200, True, 40), at="检查了")
s.add(Mark(1220, 200, False, 40), at="忘了检查")
s.add(Bubble(640, 560, "已支付的订单被加了赠品，账对不上", w=560, color=RED, icon="💥", tail=None), at="账就对不上")

# ---------------------------------------------------------------- 3. 值对象
s = v.scene("值对象：金额不只是一个 long", "不可变 · 按值比较 · 自己保证合法")
s.say("先看最小的积木。金额包成一个值对象，构造时就拒绝负数，加减时检查币种，运算返回新对象。")
code = s.add(Code(50, 130, 680, 450, """public record Money(long cents, String currency) {

    public Money {
        if (cents < 0)
            throw new DomainException("金额不能为负数");
    }

    public Money plus(Money other) {
        sameCurrency(other);          // 美元加人民币？拒绝
        return new Money(cents + other.cents, currency);
    }

    public Money minus(Money other) {
        sameCurrency(other);          // 减成负数？构造时拒绝
        return new Money(cents - other.cents, currency);
    }
}""", "java", "Money.java", size=17, type_speed=90), at="值对象")
s.focus(code, [3, 4, 5, 6], at="拒绝负数")
s.focus(code, [8, 9, 10, 11], at="检查币种")
s.add(Card(1010, 200, 420, 84, "按值比较", "两张 100 元没有区别", "🟰", AMBER, size=23), at="新对象")
s.add(Card(1010, 310, 420, 84, "不可变", "运算返回新对象", "🧊", AMBER, size=23), at="新对象")
s.add(Card(1010, 420, 420, 84, "自己保证合法", "用到它的地方不用再检查", "✅", GREEN, size=23), at="新对象")
s.say("ID 也可以做成值对象。顾客编号和商品编号是两个类型，参数传反了，编译都过不去。")
s.add(Bubble(1010, 550, "addItem(CustomerId, ProductId)", w=420, color=TEAL, icon="🔒", tail=None), at="传反了")

# ---------------------------------------------------------------- 4. 聚合
s = v.scene("聚合：一组必须一起正确的对象", "聚合根是唯一入口")
s.say("订单和它的订单行组成一个聚合，订单是聚合根。所有修改都必须经过订单，订单在改之前先检查规则。")
s.add(Panel(470, 360, 560, 400, "订单聚合", GREEN), at="一个聚合")
root = s.add(Node(470, 260, "Order", "🧾", GREEN, w=230, h=120, sub="聚合根"), at="聚合根")
lines = []
for i, n in enumerate(["咖啡 × 3", "保温杯 × 1", "茶叶 × 2"]):
    ln = s.add(Card(300 + i * 170, 460, 150, 64, n, "", "", BLUE, size=18), at="订单行")
    lines.append(ln)
    s.add(Arrow(root, ln, color=MUTED), at="订单行")
caller = s.add(Node(1030, 260, "外部代码", "🙋", BLUE, w=200, h=110), at="所有修改")
s.add(Arrow(caller, root, color=GREEN, label="addItem()"), at="必须经过订单")
s.say("想绕过订单直接改订单行？拿到的是只读列表，改不了。")
bad = s.add(Arrow(caller, lines[2], color=RED, label="直接改？", dashed=True), at="绕过订单")
s.add(Mark(880, 420, False, 46), at="改不了")
s.say("订单守住六条不变量：最多二十种商品，每行一到九十九件，优惠不超过总额，只有草稿能改，支付金额必须一致，不能重复取消。")
for i, t in enumerate(["≤ 20 种商品", "每行 1~99 件", "优惠 ≤ 总额", "只有草稿能改", "付款金额一致", "不能重复取消"]):
    s.add(Text(900 + (i % 2) * 240, 520 + (i // 2) * 44, f"{i + 1}. {t}", 21, GREEN, bold=True),
          at=["二十种", "九十九件", "不超过总额", "只有草稿", "必须一致", "重复取消"][i])

# ---------------------------------------------------------------- 5. 代码
s = v.scene("聚合根的代码：没有一个 setter", "方法名就是业务语言")
s.say("看订单的代码。没有一个公开的 set 方法，只有下单、支付、取消这些带业务含义的方法。")
code = s.add(Code(50, 130, 760, 470, """public void pay(Money amount) {
    mustBe(PLACED, "订单当前状态不能支付");
    if (!amount.equals(payable()))
        throw new DomainException("支付金额与应付不一致");
    status = PAID;
    events.add(new OrderPaid(id, amount));   // 记下事件
}

public void addItem(ProductId p, String name, Money price, int qty) {
    mustBe(DRAFT, "只有草稿订单能修改商品");
    OrderLine existing = lines.get(p);
    if (existing != null) {
        existing.changeQuantity(existing.quantity() + qty);
        return;                              // 同一商品合并成一行
    }
    if (lines.size() >= MAX_LINES)
        throw new DomainException("最多 20 种商品");
    lines.put(p, new OrderLine(p, name, price, qty));
}""", "java", "Order.java", size=16, type_speed=95), at="订单的代码")
s.focus(code, [1, 2, 3, 4, 5], at="支付")
s.say("每个方法都是先检查，再修改。失败时不会留下改了一半的状态。")
s.focus(code, [9, 10, 11, 12, 13, 14], at="先检查")
s.add(Card(1050, 230, 380, 90, "setStatus(\"PAID\")", "只是改了个字段", "❌", RED, size=22), at="先检查")
s.add(Card(1050, 360, 380, 90, "order.pay(amount)", "说清楚发生了什么", "✅", GREEN, size=22), at="再修改")
s.say("测试也变简单了。不用数据库，不用 Spring，新建一个订单，调方法，看结果。")
s.add(Card(1050, 500, 380, 90, "17 个测试 · 不到 1 秒", "new 出来就能测", "🧪", TEAL, size=22), at="不用数据库")

# ---------------------------------------------------------------- 6. 边界
s = v.scene("聚合边界怎么划", "小聚合 · 用 ID 引用 · 一个事务一个聚合")
s.say("聚合要小，只放必须同时正确的东西。库存要不要放进订单？不要。一个商品的库存会被成千上万个订单同时修改。")
o = s.add(Node(320, 280, "订单聚合", "🧾", GREEN, w=240, h=130), at="聚合要小")
st = s.add(Node(320, 500, "库存聚合", "📦", AMBER, w=240, h=120, sub="单独一个聚合"), at="库存")
s.add(Mark(480, 500, False, 40), at="不要")
for i in range(5):
    s.add(Emoji(560 + i * 50, 560, "🧾", 34, float_amp=2), at="成千上万")
s.say("聚合之间用编号引用。订单里只存顾客编号，不持有顾客对象。一个事务只改一个聚合，别的聚合靠事件慢慢跟上。")
cu = s.add(Node(960, 280, "顾客聚合", "👤", BLUE, w=240, h=130), at="顾客")
s.add(Arrow(o, cu, color=BLUE, label="只存 CustomerId", dashed=True), at="顾客编号")
s.add(Card(960, 500, 400, 90, "一个事务，一个聚合", "其他聚合靠事件跟上", "🔁", PURPLE, size=22), at="一个事务")

# ---------------------------------------------------------------- 7. 事件
s = v.scene("领域事件：先记下，保存后再发", "订单只描述发生了什么")
s.say("订单支付时，只是把已支付事件记在自己身上。应用服务保存成功以后，才把事件发出去。")
steps = [("order.pay()", "记下 OrderPaid", "📝", GREEN), ("orders.save()", "保存", "💾", BLUE),
         ("publish(events)", "保存成功后发布", "📣", PINK)]
prev = None
for i, (t, sub, e, c) in enumerate(steps):
    nd = s.add(Node(220 + i * 420, 260, t, e, c, w=280, h=130, sub=sub), at=["已支付事件", "保存成功", "发出去"][i])
    if prev:
        s.add(Arrow(prev, nd, color=MUTED), at=["已支付事件", "保存成功", "发出去"][i])
    prev = nd
s.say("要是先发短信、后保存失败，用户就收到一条假短信。订单也不负责退款，它只在取消事件里写上需要退款，支付系统自己去处理。")
s.add(Bubble(420, 480, "先发后存 = 假短信", w=320, color=RED, icon="📱", tail=None), at="假短信")
s.add(Card(900, 480, 440, 90, "OrderCancelled", "refundNeeded = true", "💸", AMBER, size=22), at="需要退款")
s.add(Card(900, 590, 440, 70, "支付系统订阅，自己去退款", "", "🏦", TEAL, size=21), at="自己去处理")

# ---------------------------------------------------------------- 8. 领域服务 + 仓储
s = v.scene("领域服务和仓储", "放不进聚合的规则 · 一次存取一整个聚合")
s.say("会员折扣要同时看订单金额和顾客等级，放进哪个聚合都别扭，就放进领域服务。它只算出优惠，能不能用，还是订单说了算。")
o2 = s.add(Node(200, 260, "Order", "🧾", GREEN, w=200, h=110), at="订单金额")
c2 = s.add(Node(200, 470, "Customer", "👤", BLUE, w=200, h=110), at="顾客等级")
ps = s.add(Node(520, 360, "PricingService", "🧮", PURPLE, w=260, h=130, sub="满 199 金牌 95 折"), at="领域服务")
s.add(Arrow(o2, ps, color=MUTED), at="领域服务")
s.add(Arrow(c2, ps, color=MUTED), at="领域服务")
s.say("仓储一次存取一整个聚合。有订单仓储，没有订单行仓储。接口写在领域层，内存还是数据库，是基础设施的事。")
s.add(Card(1000, 230, 400, 80, "OrderRepository", "存取整个订单", "🗄️", TEAL, size=22), at="订单仓储")
s.add(Card(1000, 340, 400, 80, "OrderLineRepository", "不存在", "🚫", RED, size=22), at="没有订单行仓储")
s.add(Card(1000, 470, 400, 80, "InMemory / Jdbc", "实现在基础设施层", "🔌", MUTED, size=22), at="基础设施")

# ---------------------------------------------------------------- 9. 应用服务 + 依赖
s = v.scene("应用服务：只编排，不写规则", "取出 · 调方法 · 保存 · 发事件")
s.say("应用服务一个用例一个方法，永远是四步：取出聚合，调业务方法，保存，发事件。里面一个 if 都没有。事务边界也在这一层。")
for i, (t, e) in enumerate([("取出聚合", "📤"), ("调业务方法", "⚙️"), ("保存", "💾"), ("发事件", "📣")]):
    s.add(Card(200 + i * 290, 210, 250, 80, f"{i + 1}. {t}", "", e, ORANGE, size=22),
          at=["取出聚合", "调业务方法", "保存", "发事件"][i])
s.add(Text(640, 280, "@Transactional 加在这一层，一个用例一个事务", 22, MUTED), at="事务边界")
s.say("依赖只往一个方向走。应用层依赖领域层，基础设施实现领域层的接口，领域层谁都不依赖，所以不用数据库就能测试全部规则。")
la = s.add(Card(640, 360, 520, 66, "应用层  OrderApplicationService", "", "🧑‍💼", ORANGE, size=21), at="应用层")
ld = s.add(Card(640, 465, 520, 66, "领域层  Order · Money · PricingService", "", "💎", GREEN, size=21), at="领域层")
li = s.add(Card(640, 570, 520, 60, "基础设施  InMemory / Jdbc 仓储", "", "🔌", MUTED, size=21), at="基础设施")
s.add(Arrow(la, ld, color=MUTED), at="依赖领域层")
s.add(Arrow(li, ld, color=MUTED, dashed=True, label="实现接口"), at="实现领域层的接口")
s.add(Pulse(ld, GREEN, duration=2.5), at="谁都不依赖")

# ---------------------------------------------------------------- 10. 什么时候用
s = v.scene("什么时候用 DDD 战术设计？", "核心复杂模块用，增删改查别用")
s.say("规则多、状态变化复杂、规则在多处重复还被绕过过，又是要长期维护的核心业务，就值得用。")
s.bullets(80, 200, [("✅", "规则多，状态变化复杂"), ("✅", "规则重复、被绕过过"), ("✅", "核心业务，长期维护")],
          ats=["规则多", "被绕过过", "核心业务"], size=24, gap=74, max_w=480)
s.say("后台配置这类增删改查、只读报表、短命的活动页，用简单的写法就好。一个项目里可以混着用。")
s.bullets(700, 200, [("💤", "增删改查为主的后台"), ("💤", "只读报表、导出"), ("💤", "短命的活动页")],
          ats=["增删改查", "只读报表", "活动页"], size=24, gap=74, max_w=480)
s.add(Text(640, 500, "一个项目里可以混用：核心用 DDD，边缘写简单", 26, AMBER, bold=True), at="混着用")

# ---------------------------------------------------------------- 11. 总结
s = v.scene("一句话总结", "让对象自己守住自己的规则")
s.say("值对象封装概念，聚合根守住不变量，事件记录发生了什么，领域服务放跨聚合的规则，仓储整存整取，应用服务只编排。")
for i, (n, t, e, c) in enumerate(PAIRS[:6]):
    s.add(Card(240 + (i % 3) * 400, 220 + (i // 3) * 120, 360, 90, t, "", e, c, size=24),
          at=["值对象", "聚合根", "聚合根", "事件", "领域服务", "仓储"][i])
s.say("下一节，我们把视角拉到整个模块：每一层到底放什么，贫血和充血放在一起比一比。")
s.add(Card(640, 520, 620, 86, "让对象自己守住自己的规则", "外面只能通过业务方法来改它", "🛡️", GREEN, size=26), at="下一节")

if __name__ == "__main__":
    v.main("../ch03-05-ddd-tactical.mp4")
