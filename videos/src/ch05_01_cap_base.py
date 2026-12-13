"""
第 5 章第 1 节视频：CAP 与 BASE

预览：python ch05_01_cap_base.py --preview /tmp/p.png
生成：python ch05_01_cap_base.py ../ch05-01-cap-base.mp4
"""
from explainer import *

v = Video("第 5 章 · 分布式系统的核心问题", "5.1 CAP 与 BASE", accent=TEAL, accent2=BLUE)

# ---------------------------------------------------------------- 1. 片头
v.cover("CAP 与 BASE", "为什么不能什么都要",
        "这一节我们聊分布式系统里最基础的一个定理，C A P。它回答一个问题：数据存了好几份，网络断了的时候，系统到底该怎么办。",
        ["🏪", "🔌", "⚖️", "🌐"])

# ---------------------------------------------------------------- 2. 比喻
s = v.scene("两家分店，一本账", "生活比喻")
s.say("我们的餐厅开成了连锁店，北京店和上海店，一起卖一道限量招牌菜，每天只有十份。")
bj = s.add(Node(300, 300, "北京店", "🏪", BLUE, w=190, h=150), at="北京店")
sh = s.add(Node(980, 300, "上海店", "🏬", PURPLE, w=190, h=150), at="上海店")
s.add(Emoji(640, 165, "🍲", 64, float_amp=4), at="招牌菜")
s.add(Text(640, 220, "限量 10 份", 24, AMBER, bold=True), at="十份")
s.say("两家店各有一本账本，靠一根电话线同步。北京卖出一份，马上打电话告诉上海。")
line = s.add(Arrow(bj, sh, BLUE, "电话线同步账本", both=True), at="电话线")
fl = s.add(Flow(line, BLUE, count=2, speed=0.45, icon="📞", size=8), at="打电话")
s.add(Card(300, 470, 240, 64, "北京账本：9", icon="📒", color=BLUE, size=21), at="北京卖出")
s.add(Card(980, 470, 240, 64, "上海账本：9", icon="📒", color=PURPLE, size=21), at="告诉上海")
s.say("有一天，电话线断了。这在软件里叫网络分区：机器都活着，只是彼此联系不上。")
s.hide(fl, at="断了")
s.add(Mark(500, 300, ok=False, size=64), at="断了")
s.add(Bubble(640, 560, "网络分区：都活着，但联系不上", w=400, color=RED, icon="⚡"), at="网络分区")
s.say("这时上海店来了一位客人，要点招牌菜。店长该怎么办？")
s.add(Emoji(1170, 300, "🧑", 70, float_amp=3), at="客人")
s.add(Bubble(1080, 160, "来一份招牌菜！", w=250, color=AMBER), at="要点")

# ---------------------------------------------------------------- 3. 三个字母
s = v.scene("C、A、P 三个字母", "大白话")
s.say("先认识三个字母。C 是一致性：不管问哪个副本，答案都一样，而且是最新的。")
c1 = s.add(Card(230, 320, 330, 280, "C 一致性", "问谁都一样，而且是最新的", "🎯", TEAL, layout="col", size=26,
                sub_size=20), at="C 是一致性")
s.say("A 是可用性：只要机器没坏，问它就一定给答复，不会说我不知道。")
s.add(Card(640, 320, 330, 280, "A 可用性", "只要店开着，就给客人上菜", "🙋", GREEN, layout="col", size=26,
           sub_size=20), at="A 是可用性")
s.say("P 是分区容错：网络断了，系统不能整个崩掉。")
p_card = s.add(Card(1050, 320, 330, 280, "P 分区容错", "电话线断了，店也不能关门", "🔌", AMBER, layout="col",
                    size=26, sub_size=20), at="P 是分区容错")
s.say("重点来了。分布式系统里网络一定会断，所以 P 不能不要。真正的选择题是：断网那一刻，选 C 还是选 A。")
s.add(Pulse(p_card, AMBER, duration=4), at="P 不能不要")
s.add(Text(640, 540, "不是三选二，而是：分区时 C 和 A 二选一", 30, AMBER, bold=True), at="真正的选择题")

# ---------------------------------------------------------------- 4. 二选一
s = v.scene("网络断了：选 C 还是选 A", "两种店长")
s.say("选 C 的店长说：不好意思，我联系不上北京，不确定还有没有，您稍后再来。账本永远不会错，但客人被拒绝了。")
s.add(Panel(330, 370, 560, 440, "选 C：先不卖", TEAL), at=0.0)
s.add(Emoji(330, 250, "🙅", 90, float_amp=3), at="不好意思")
s.add(Bubble(330, 360, "稍后再来吧", w=220, color=TEAL), at="稍后再来")
s.bullets(110, 470, [("✅", "数据永远正确"), ("❌", "分区期间不可用")], ats=["永远不会错", "被拒绝"], size=26,
          gap=58, max_w=420)
s.say("选 A 的店长说：没问题，给您上菜。客人很满意，可北京店也可能正在卖同一份。")
s.add(Panel(950, 370, 560, 440, "选 A：照常卖", GREEN), at=0.0)
s.add(Emoji(950, 250, "🍲", 90, float_amp=3), at="给您上菜")
s.add(Bubble(950, 360, "没问题，马上上菜", w=260, color=GREEN), at="没问题")
s.bullets(730, 470, [("✅", "永远有回应"), ("⚠️", "数据可能是旧的、冲突的")], ats=["很满意", "同一份"], size=26,
          gap=58, max_w=420)

# ---------------------------------------------------------------- 5. 选 A 之后怎么对账
s = v.scene("选 A 之后：电话通了怎么对账", "合并冲突")
s.say("我们来算一笔账。分区期间，北京卖了一份，上海也卖了一份，两边账本都写着九。")
cards = [s.add(Card(330, 175, 300, 70, "北京账本", icon="📒", color=BLUE, size=24), at="北京卖了"),
         s.add(Counter(330, 260, 10, 9, size=52, color=BLUE), at="北京卖了"),
         s.add(Card(950, 175, 300, 70, "上海账本", icon="📒", color=PURPLE, size=24), at="上海也卖了"),
         s.add(Counter(950, 260, 10, 9, size=52, color=PURPLE), at="上海也卖了")]
s.say("如果用最后写入者胜出来合并，谁的时间新听谁的，结果还是九。卖了两份只扣了一份，一次扣减被覆盖了。")
cards += [s.add(Card(330, 400, 460, 90, "最后写入者胜出 LWW", "谁的时间戳新，就听谁的", "🕒", RED, size=23,
                     sub_size=18), at="最后写入者胜出"),
          s.add(Text(300, 510, "合并结果：9 份", 30, RED, bold=True), at="结果还是九"),
          s.add(Mark(480, 510, ok=False, size=46), at="被覆盖了")]
s.say("如果按操作合并，把北京减一、上海减一都记下来再重算，结果是八，一次都不丢。这就叫最终一致。")
cards += [s.add(Card(950, 400, 460, 90, "按操作合并", "北京 -1，上海 -1，都算上", "🧮", GREEN, size=23,
                     sub_size=18), at="按操作合并"),
          s.add(Text(920, 510, "合并结果：8 份", 30, GREEN, bold=True), at="结果是八"),
          s.add(Mark(1100, 510, ok=True, size=46), at="一次都不丢")]
s.say("可如果只剩最后一份，两边都卖出，合并后就是负一，超卖了。这时只能靠业务补偿：道歉、退款、送优惠券。")
for el in cards:
    s.hide(el, at="可如果")
s.add(Text(640, 170, "只剩 1 份，两边都卖出", 30, FG, bold=True), at="只剩最后一份")
s.add(Counter(640, 290, 1, -1, size=110, color=RED, duration=1.5), at="负一")
s.add(Emoji(480, 450, "🙇", 80, float_amp=3), at="道歉")
s.add(Emoji(640, 450, "💸", 80, float_amp=3), at="退款")
s.add(Emoji(800, 450, "🎁", 80, float_amp=3), at="优惠券")
s.add(Text(640, 565, "选 A 的代价：超卖了，要靠业务补偿", 28, AMBER, bold=True), at="补偿")

# ---------------------------------------------------------------- 6. 多数派
s = v.scene("选 C 又不想全停：多数派", "Quorum")
s.say("如果选 C，又不想一断网就全部停业，常用多数派。部署三个副本，写入至少要两个副本确认。")
n1 = s.add(Node(280, 215, "北京", "🏪", BLUE, w=160, h=130), at="三个副本")
n2 = s.add(Node(280, 500, "广州", "🏯", BLUE, w=160, h=130), at="三个副本")
n3 = s.add(Node(960, 355, "上海", "🏬", PURPLE, w=160, h=130), at="三个副本")
a12 = s.add(Arrow(n1, n2, GREEN, "同步确认", both=True), at="两个副本确认")
s.add(Flow(a12, GREEN, count=2, speed=0.5), at="两个副本确认")
s.say("网络分成两半：北京加广州是两个，超过半数，继续服务；上海只有自己，主动暂停。")
s.add(Line(620, 140, 620, 600, RED, 3, dashed=True), at="分成两半")
s.add(Emoji(620, 370, "⚡", 60), at="分成两半")
s.add(Panel(280, 357, 320, 455, "多数 2/3", GREEN), at="超过半数")
s.add(Mark(475, 357, ok=True, size=50), at="继续服务")
s.add(Panel(960, 355, 300, 280, "少数 1/3", RED, dashed=True), at="只有自己")
s.add(Mark(1150, 355, ok=False, size=50), at="主动暂停")
s.say("ZooKeeper、etcd、Consul 都是这么做的，所以它们推荐部署三台或五台，而且一定是奇数。")
s.add(Card(960, 560, 480, 70, "ZooKeeper · etcd · Consul", "3 台或 5 台，必须是奇数", "🗳️", AMBER, size=21,
           sub_size=17), at="ZooKeeper")

# ---------------------------------------------------------------- 7. 代码
s = v.scene("代码里的区别：只有一个判断", "cap_demo.py")
s.say("代码里，C 和 A 的区别只有一个判断：写之前，先看自己能不能联系上多数副本。联系不上，就抛出异常。")
code = s.add(Code(50, 125, 720, 480, '''
def add(self, node, key, delta):
    if self.mode == "CP" and not self.has_majority(node):
        # 选 C：联系不上多数副本，宁可报错
        raise Unavailable("拒绝这次写入")
    op_id = f"op{next(self.op_seq)}@{node}"
    for n in self.reachable(node):
        # 能联系上的副本，都同步写一份
        self.replicas[n].apply(key, op_id, delta)

def heal(self):
    # 选 A：网络恢复后，按操作合并
    all_ops = {}
    for r in self.replicas.values():
        all_ops.update(r.ops)      # 取并集，一个都不丢
''', "python", "python/cap_demo.py", size=18, type_speed=70), at=0.0)
s.focus(code, [2, 3, 4], at="一个判断")
s.add(Card(1010, 230, 400, 110, "场景 2 · 选 C", "上海店卖出 → 拒绝写入", "🛑", TEAL, size=22, sub_size=18),
      at="抛出异常")
s.say("选 A 就是去掉这个判断，先在本地写；等网络恢复，再把两边的操作取并集，重新算一遍。")
s.focus(code, [10, 11, 12, 13, 14], at="网络恢复")
s.add(Card(1010, 400, 400, 110, "场景 3b · 选 A", "合并后 8 份，最终一致", "✅", GREEN, size=22, sub_size=18),
      at="重新算一遍")
s.add(Text(1010, 530, "Java 版：CapDemo.java，逻辑完全一样", 19, MUTED), at="重新算一遍")

# ---------------------------------------------------------------- 8. 点名
s = v.scene("点名：常见组件偏 C 还是偏 A", "工具")
s.say("点一下常见组件。ZooKeeper、etcd、Consul 偏 C P，靠多数派投票。Eureka 偏 A P，宁可留着可能下线的实例。"
      "Nacos 两种都有，Cassandra 偏 A P，Redis 主从是异步复制，也偏 A P。")
s.table(80, 135, [250, 170, 680], ["组件", "倾向", "分区时的表现"], [
    ["ZooKeeper", "CP", "少数派停止服务，选主期间不能写"],
    ["etcd / Consul", "CP", "Raft 多数派，Kubernetes 的大脑"],
    ["Eureka", "AP", "自我保护：宁可留着旧实例"],
    ["Nacos", "AP / CP", "临时实例 AP，持久实例 CP"],
    ["Cassandra", "AP", "默认写一个副本就成功，一致性可调"],
    ["Redis 主从", "偏 AP", "异步复制，切换时可能丢写入"],
], ats=["ZooKeeper", "etcd", "Eureka", "Nacos", "Cassandra", "Redis"], row_h=60, size=21)
s.say("所以注册中心一般选 A P；分布式锁、选主这种错了会出大事的，才用 C P 的 etcd 或 ZooKeeper。")
s.add(Pulse((630, 375, 555, 60), GREEN, pad=4, duration=3), at="注册中心")
s.add(Pulse((630, 255, 555, 60), AMBER, pad=4, duration=3), at="分布式锁")

# ---------------------------------------------------------------- 9. BASE
s = v.scene("BASE：大多数互联网系统的选择", "BA · S · E")
s.say("大多数互联网系统选的是 BASE。第一是基本可用：出问题时允许损失一部分功能，比如大促时关掉猜你喜欢，保住下单。")
s.add(Card(230, 290, 330, 250, "基本可用", "大促关掉「猜你喜欢」，保住下单", "🛟", BLUE, layout="col", size=26,
           sub_size=19), at="基本可用")
s.say("第二是软状态，允许有中间状态，比如订单显示支付确认中。第三是最终一致，积分晚几秒到账，但一定会到。")
s.add(Card(640, 290, 330, 250, "软状态", "订单显示「支付确认中」", "⏳", PURPLE, layout="col", size=26,
           sub_size=19), at="软状态")
s.add(Card(1050, 290, 330, 250, "最终一致", "积分晚几秒到账，但一定会到", "🔁", GREEN, layout="col", size=26,
           sub_size=19), at="最终一致")
s.say("代价是你要自己处理重复消息、失败补偿和对账，这正是这一章后面几节要讲的内容。")
s.add(Card(300, 520, 280, 70, "幂等 · 5.3 节", icon="🔂", color=AMBER, size=22), at="重复消息")
s.add(Card(640, 520, 280, 70, "补偿 · 5.4 节", icon="↩️", color=AMBER, size=22), at="失败补偿")
s.add(Card(980, 520, 280, 70, "定期对账", icon="🧾", color=AMBER, size=22), at="对账")

# ---------------------------------------------------------------- 10. 决策树
s = v.scene("每一类数据，怎么选", "决策树")
s.say("最后用一棵树来选。数据错了会直接赔钱吗？会，就选 C P。不会，再看它是不是用来做锁和选主，是的话也选 C P。"
      "剩下的，看冲突能不能自动合并：能，就 A P 加按操作合并；不能，就用最后写入者胜出，或者交给人工。")
s.tree({
    "q1": (560, 165, "错了会直接赔钱吗？", "q"),
    "a1": (240, 295, "CP：单主写或多数派", "a"),
    "q2": (820, 295, "用来做锁、选主吗？", "q"),
    "a2": (560, 430, "CP：etcd / ZooKeeper", "a"),
    "q3": (1010, 430, "冲突能自动合并吗？", "q"),
    "a3": (850, 565, "AP + 按操作合并", "a"),
    "a4": (1110, 565, "AP + LWW 或人工", "x"),
}, [("q1", "a1", "会"), ("q1", "q2", "不会"), ("q2", "a2", "是"), ("q2", "q3", "否"),
    ("q3", "a3", "能"), ("q3", "a4", "不能")],
    ats=["赔钱", "就选", "锁和选主", "也选", "自动合并", "按操作合并", "交给人工"], w=220, h=60, size=18)
s.say("记住，不是整个系统选一次，而是每一类数据各自选：余额选 C，浏览量选 A。")
s.add(Card(230, 470, 340, 130, "按数据分类选", "余额选 C，浏览量选 A", "💡", TEAL, size=24, sub_size=19),
      at="每一类数据")

# ---------------------------------------------------------------- 11. 总结
s = v.scene("一句话总结", "5.1 小结")
s.say("总结一下：网络分区时，只能在一致和可用之间二选一。错了会赔钱的选 C，旧一点没关系、拒绝服务更糟的选 A。"
      "选了 A，就要用 BASE 的思路，靠合并、幂等、补偿和对账，让数据最终一致。")
s.bullets(120, 200, [("🔌", "分区时，C 和 A 只能二选一"), ("💰", "错了会赔钱的数据：选 C"),
                     ("📰", "旧一点没关系的数据：选 A"), ("🔁", "选 A 之后：合并、幂等、补偿、对账")],
          ats=["二选一", "赔钱的选", "旧一点没关系", "BASE"], size=28, gap=88, max_w=640)
s.add(Emoji(1040, 360, "⚖️", 170, float_amp=6), at=0.1)

if __name__ == "__main__":
    v.main("../ch05-01-cap-base.mp4")
