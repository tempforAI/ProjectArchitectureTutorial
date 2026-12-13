"""
第 6 章第 4 节视频：团队大了，拆成微服务（约 4 分钟）

预览：python ch06_04_microservices.py --preview /tmp/ch6_p.png
生成：python ch06_04_microservices.py ../ch06-04-microservices.mp4
"""
from __future__ import annotations

from explainer import (AMBER, BLUE, GREEN, MUTED, ORANGE, PINK, PURPLE, RED, TEAL, Arrow, Bubble, Card,
                       Code, Counter, Emoji, Flow, Mark, Node, Panel, Pulse, Text, Video)

v = Video("第 6 章 · 贯穿实战", "6.4 拆成微服务", accent=BLUE, accent2=AMBER)

# ---------------------------------------------------------------- 片头
v.cover("团队大了：拆成微服务", "电商下单系统的十年演进 · 第 4 步",
        "第五年，系统不慢了，慢的是人。改一行代码，要等一周才能上线。这一节，我们开分店。",
        ["🏪", "🚪", "📦", "🧾"])

# ---------------------------------------------------------------- 1. 信号
s = v.scene("第五年发生了什么", "慢的不是系统，是人")
s.say("研发从八个人涨到四十个人，分成五个小组，全挤在一个代码仓库里。每周只有一个发布窗口。")
s.add(Counter(220, 230, 8, 40, size=64, color=BLUE, fmt="{:.0f} 人"), at="四十个人")
s.add(Text(220, 310, "5 个小组，1 个仓库", 24, MUTED), at="五个小组")
s.say("上个季度回滚了六次，每次都是别的组的改动出问题，大家一起陪着回滚。推荐模块一次内存泄漏，把下单也拖停了四分钟。")
for i, (ic, name, sub, col, at) in enumerate([("↩️", "发布回滚 6 次", "别人的改动，一起陪绑", ORANGE, "回滚了六次"),
                                              ("🧨", "推荐内存泄漏", "下单停了 4 分钟", RED, "内存泄漏"),
                                              ("🐘", "只能整体扩容", "商品要 20 倍，订单只要 3 倍", AMBER, 0.97)]):
    s.add(Card(820, 200 + i * 105, 600, 88, name, sub=sub, icon=ic, color=col, size=24, layout="row"), at=at)
s.say("注意，这里没有一条是性能扛不住。问题是，一个部署单元里挤了太多团队。")
s.add(Text(640, 590, "不是 QPS 太高，是一个部署单元挤了太多团队", 28, AMBER, bold=True), at="没有一条")

# ---------------------------------------------------------------- 2. 比喻
s = v.scene("先打个比方", "开分店，各管一块")
s.say("面馆做成了大酒楼，四十个厨师挤在一个厨房。老板把它分成凉菜间、热菜间、面点间，各管一块。")
kitchens = []
for i, (ic, name, col, at) in enumerate([("🥗", "凉菜间", GREEN, "凉菜间"), ("🍳", "热菜间", ORANGE, "热菜间"),
                                         ("🥟", "面点间", PURPLE, "面点间")]):
    kitchens.append(s.add(Node(820, 175 + i * 135, name, ic, col, w=170, h=110), at=at))
s.say("每个档口有自己的冰箱，别人不能伸手拿，要什么到窗口说。门口有个迎宾，客人不用知道后面有几个档口。")
for i, k in enumerate(kitchens):
    s.add(Card(1080, 175 + i * 135, 200, 60, "自己的冰箱", icon="🧊", color=TEAL, size=18, layout="row"), at="自己的冰箱")
door = s.add(Node(300, 310, "迎宾", "🚪", AMBER, w=170, h=130, sub="API 网关"), at="迎宾")
for k in kitchens:
    s.add(Arrow(door, k, color=AMBER), at="客人不用知道")
s.say("代价是要跑腿传单，一道菜两个档口配合，一个做砸了，另一个就得撤回。")
s.add(Bubble(640, 580, "跑腿 = 网络调用；撤回 = 补偿", w=480, icon="🏃", tail=None, color=RED), at="跑腿")

# ---------------------------------------------------------------- 3. 选项
s = v.scene("有哪些选项", "怎么拆，拆多少")
s.say("四个选项：继续单体但管得更严；拆服务但共享一个数据库；按业务拆，各自数据库；推倒重写。加权打分。")
s.table(110, 160, [360, 150, 150, 150, 220],
        ["方案", "独立发布", "故障隔离", "迁移风险", "加权总分"],
        [["继续单体，管得更严", "2", "1", "5", "54"],
         ["拆服务，共享数据库", "3", "3", "4", "67"],
         ["按业务拆，各自数据库", "5", "5", "3", "83"],
         ["推倒重写", "5", "5", "1", "75"]],
        ats=["管得更严", "共享一个数据库", "各自数据库", "推倒重写"], row_h=60, size=23,
        header_color=BLUE, highlight_col=4)
s.say("共享数据库最危险，服务拆开了，表还连着，改个字段五个组开会。推倒重写，风险一票否决。")
s.add(Mark(1110, 310, ok=False, size=40), at="最危险")
s.add(Mark(1110, 430, ok=False, size=40), at="一票否决")
s.say("所以选各自数据库，但不一口气拆完。")
s.add(Pulse((570, 370, 470, 30), color=GREEN, duration=4), at="选各自数据库")
s.add(Bubble(640, 540, "数据库不拆，服务拆了等于没拆", w=480, icon="🗄️", tail=None, color=AMBER), at="不一口气")

# ---------------------------------------------------------------- 4. 拆分顺序
s = v.scene("先拆哪个", "按业务切，按收益排")
s.say("按业务切，不按技术层切。好在第一天就是模块化单体，沿着现成的边界切就行。")
s.add(Card(640, 170, 760, 66, "按业务能力切，沿着模块化单体的边界", icon="✂️", color=PURPLE, size=24, layout="row"),
      at="按业务切")
s.say("第一个拆商品，读量最大，依赖最少。第二个拆库存，边界清楚，秒杀还要单独加固。剩下的单体瘦身，就是订单服务。")
steps = [("🛍️", "1 商品服务", "读量最大，依赖少", GREEN, "第一个拆商品"),
         ("📦", "2 库存服务", "边界清楚，秒杀热点", TEAL, "第二个拆库存"),
         ("🧾", "3 订单服务", "单体瘦身而来", BLUE, "瘦身")]
prev = None
for i, (ic, name, sub, col, at) in enumerate(steps):
    c = s.add(Card(240 + i * 400, 330, 320, 110, name, sub=sub, icon=ic, color=col, size=26), at=at)
    if prev is not None:
        s.add(Arrow(prev, c, color=MUTED), at=at)
    prev = c
s.say("积分短信物流已经是 Kafka 消费者，先不动。第一批只拆三个，不是三十个。")
s.add(Card(440, 510, 460, 70, "积分、短信、物流：先不动", icon="⏸️", color=MUTED, size=22, layout="row"), at="先不动")
s.add(Text(980, 510, "三个，不是三十个", 30, AMBER, bold=True), at="不是三十个")

# ---------------------------------------------------------------- 5. 绞杀者
s = v.scene("绞杀者模式", "一边营业一边装修")
s.say("怎么一边营业一边拆？先在单体前面放一个网关，所有流量还是转给单体。")
user = s.add(Node(130, 340, "用户", "📱", PINK, w=140, h=120), at="网关")
gw = s.add(Node(400, 340, "API 网关", "🚪", AMBER, w=170, h=130, sub="Spring Cloud Gateway"), at="网关")
s.add(Arrow(user, gw, color=PINK), at="网关")
legacy = s.add(Node(980, 520, "旧单体", "🏚️", MUTED, w=170, h=120), at="转给单体")
a_l = s.add(Arrow(gw, legacy, color=MUTED, label="还没迁的"), at="转给单体")
s.say("商品服务上线，就把 products 的路由改过去。出了问题，改回来，几秒钟的事。")
prod = s.add(Node(980, 180, "商品服务", "🛍️", GREEN, w=170, h=110), at="商品服务上线")
a_p = s.add(Arrow(gw, prod, color=GREEN, label="/products"), at="路由改过去")
s.add(Flow(a_p, count=2, speed=0.6, color=GREEN), at="路由改过去")
s.add(Bubble(560, 560, "随时能退回旧单体", w=320, icon="↩️", tail=None, color=GREEN), at="改回来")
s.say("一个功能一个功能地迁，旧单体越来越薄，最后下线。前端从头到尾只认网关这一个地址。")
order = s.add(Node(1150, 350, "订单服务", "🧾", BLUE, w=170, h=110), at="一个功能")
s.add(Arrow(gw, order, color=BLUE, label="/orders"), at="一个功能")
s.add(Flow(a_l, count=1, speed=0.3, color=MUTED), at="越来越薄")

# ---------------------------------------------------------------- 6. 数据迁移
s = v.scene("数据迁移", "最难的一步，每步都能回退")
s.say("代码拆开很快，数据拆开才是硬仗。先建新库，再用 Canal 或 Debezium 监听 binlog，把数据持续同步过去。")
mig = [("🆕", "建新库", "建新库"), ("🔄", "全量 + 增量同步", "binlog"), ("👀", "影子读对比", "影子读"),
       ("📖", "切读", "先切读"), ("✍️", "切写", "再切写"), ("🗑️", "下线旧表", "下线")]
for i, (ic, name, at) in enumerate(mig):
    if i == 2:
        s.say("然后影子读，新旧两边都读，不一致就记日志。对比几天没问题，先切读，再切写，最后下线旧表。")
    col = [MUTED, TEAL, PURPLE, BLUE, ORANGE, GREEN][i]
    s.add(Card(240 + (i % 3) * 400, 220 + (i // 3) * 130, 340, 90, f"{i + 1} {name}", icon=ic, color=col, size=24,
               layout="row"), at=at)
s.say("拆库以后跨库 JOIN 没了。订单表里冗余一份商品名，就是下单那一刻的快照。")
s.add(Card(640, 540, 720, 76, "orders.product_name：下单那一刻的快照", icon="📸", color=AMBER, size=22, layout="row"),
      at="冗余")

# ---------------------------------------------------------------- 7. Saga
s = v.scene("跨服务下单", "本地事务没了，用 Saga")
s.say("以前扣库存和建订单是一个事务。现在库存在另一个服务的另一个库，一个事务包不住了。我们用 Saga。")
o = s.add(Node(200, 330, "订单服务", "🧾", BLUE, w=170, h=130), at="Saga")
inv = s.add(Node(1080, 330, "库存服务", "📦", TEAL, w=170, h=130), at="另一个服务")
s.say("第一步，订单服务本地建单，状态 PENDING。第二步，调库存服务扣减。成功，订单改成待支付。")
s.add(Card(640, 180, 460, 66, "1 本地建单 PENDING", icon="📝", color=MUTED, size=22, layout="row"), at="第一步")
a_d = s.add(Arrow(o, inv, color=TEAL, label="2 扣库存（带订单号）"), at="第二步")
s.add(Flow(a_d, count=1, speed=0.5, color=TEAL), at="第二步")
s.add(Card(640, 470, 460, 66, "3a 成功 → UNPAID", icon="✅", color=GREEN, size=22, layout="row"), at="成功")
s.say("如果超时了，不能当成没扣，可能扣了只是响应丢了。所以一律调还库存来补偿，再把订单取消。")
s.add(Card(640, 560, 460, 66, "3c 超时 → 还库存 + 取消", icon="↩️", color=RED, size=22, layout="row"), at="补偿")
s.add(Bubble(1050, 520, "超时 ≠ 没做", w=230, icon="⚠️", tail=None, color=RED), at="不能当成没扣")

# ---------------------------------------------------------------- 8. 幂等
s = v.scene("库存服务", "两个接口都按订单号幂等")
s.say("这就要求库存的扣减和还库存，都按订单号幂等。靠一张流水表，订单号是主键。")
code = s.add(Code(60, 150, 700, 330, """def deduct(order_id, product_id, qty):
    st = status_of(order_id)
    if st == "DEDUCTED":
        return "ALREADY_DEDUCTED"      # 重复请求
    if st == "RELEASED":
        raise ApiError(409, "订单已取消")  # 防悬挂
    insert_log(order_id, "DEDUCTED")   # 主键挡并发
    ok = update_stock_if_enough(product_id, qty)
    if not ok:
        raise ApiError(409, "库存不足")  # 一起回滚
    return "DEDUCTED\"""", "python", "inventory-service（简化）", size=18, type_speed=80), at="流水表")
s.add(Card(1030, 240, 400, 90, "inventory_log", sub="主键：订单号", icon="🗂️", color=TEAL, size=24), at="流水表")
s.say("同一个扣减来两次，第二次直接返回。还库存先到、扣减后到，就拒绝扣减，这叫防悬挂。")
s.focus(code, [3, 4], at="来两次")
s.focus(code, [5, 6], at="防悬挂")
s.say("补偿也失败了怎么办？只能靠定时对账任务，再补一次。")
s.add(Card(1030, 420, 400, 90, "定时对账任务", sub="补偿失败的兜底", icon="⏰", color=ORANGE, size=24),
      at="对账任务")

# ---------------------------------------------------------------- 9. 跑起来
s = v.scene("跑起来看看", "所有请求只发给网关")
s.say("跑一下示例。三十个人同时抢十双鞋，扣库存变成了跨服务调用，照样成功十单，一双不多卖。")
s.add(Card(330, 200, 520, 100, "30 人抢 10 双", sub="成功 10 · 库存不足 20 · 剩余 0", icon="👟", color=GREEN, size=26),
      at="三十个人")
s.say("订单服务扣完库存自己出错，库存被补偿回来，还是一百。")
s.add(Card(330, 340, 520, 100, "扣完库存后出错", sub="库存 100 → 100，已补偿", icon="↩️", color=BLUE, size=26),
      at="补偿回来")
s.say("把库存服务停掉：商品详情照常打开，只是库存显示为空。下单返回五零三，订单取消。一个服务挂了，没有拖垮全部。")
inv2 = s.add(Node(960, 200, "库存服务", "📦", RED, w=170, h=110), at="停掉")
s.add(Mark(1050, 150, ok=False, size=46), at="停掉")
s.add(Card(960, 350, 420, 80, "商品详情：stock = null", icon="🛍️", color=AMBER, size=22, layout="row"), at="照常打开")
s.add(Card(960, 450, 420, 80, "下单：503，订单取消", icon="🧾", color=ORANGE, size=22, layout="row"), at="五零三")
s.add(Text(640, 580, "一个服务挂了，没有拖垮全部", 30, GREEN, bold=True), at="没有拖垮")

# ---------------------------------------------------------------- 10. 代价 + 早晚
s = v.scene("付出了什么代价", "这十年里代价最大的一步")
s.say("这是十年里代价最大的一步。多了网络调用，要写补偿和对账，一个应用变成四个，排查要靠请求 id 和链路追踪。")
for i, (ic, txt, col, at) in enumerate([("🌐", "网络调用：会慢、会失败", BLUE, "网络调用"),
                                        ("↩️", "补偿 + 对账", ORANGE, "补偿和对账"),
                                        ("🧩", "1 个应用 → 4 个", PURPLE, "四个"),
                                        ("🔍", "请求 id + 链路追踪", TEAL, "请求 id")]):
    s.add(Card(330, 190 + i * 80, 520, 66, txt, icon=ic, color=col, size=22, layout="row"), at=at)
s.say("八个人就拆十五个服务，一个人管两三个，开发比单体还慢。一百个人还挤在单体里，边界烂成一团，拆的成本翻几倍。")
s.add(Card(950, 220, 460, 110, "太早", sub="8 个人 15 个服务", icon="🐣", color=AMBER, size=28), at="八个人")
s.add(Card(950, 390, 460, 110, "太晚", sub="100 人挤一个单体", icon="🚒", color=RED, size=28), at="一百个人")
s.add(Bubble(640, 570, "模块化单体要提前做好", w=400, icon="🧱", tail=None, color=GREEN), at="边界烂成一团")

# ---------------------------------------------------------------- 11. 下一步 + 工具
s = v.scene("工具点名与总结", "下一步：大促来了")
s.say("点名的工具：网关用 Spring Cloud Gateway，也可以用 APISIX、Kong。服务发现和配置用 Nacos。数据迁移用 Canal、Debezium。")
tools = [("🚪", "Spring Cloud Gateway", "Java 网关", AMBER, "Spring Cloud"),
         ("🦍", "APISIX / Kong", "通用网关", PINK, "APISIX"),
         ("🧭", "Nacos", "服务发现 + 配置", BLUE, "Nacos"),
         ("🔄", "Canal / Debezium", "binlog 同步", TEAL, "Canal")]
for i, (ic, name, sub, col, at) in enumerate(tools):
    s.add(Card(340 + (i % 2) * 600, 180 + (i // 2) * 110, 520, 90, name, sub=sub, icon=ic, color=col, size=22,
               layout="row"), at=at)
s.say("一句话总结：拆服务解决的是人的问题，数据库要一起拆，一次拆一个。下一节，大促来了，流量一冲，故障会沿着调用链传开。")
s.add(Text(640, 430, "拆服务解决人的问题，数据库一起拆，一次拆一个", 30, BLUE, bold=True), at="一句话")
s.add(Card(640, 550, 560, 90, "下一节：6.5 大促来了", sub="限流、熔断、降级", icon="🎉", color=AMBER, size=26),
      at="下一节")

if __name__ == "__main__":
    v.main("../ch06-04-microservices.mp4")
