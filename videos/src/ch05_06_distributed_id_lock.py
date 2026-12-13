"""
第 5 章第 6 节视频：分布式 ID 与分布式锁

预览：python ch05_06_distributed_id_lock.py --preview /tmp/p.png
生成：python ch05_06_distributed_id_lock.py ../ch05-06-distributed-id-lock.mp4
"""
from explainer import *

v = Video("第 5 章 · 分布式系统的核心问题", "5.6 分布式 ID 与分布式锁", accent=TEAL, accent2=PURPLE)

# ---------------------------------------------------------------- 1. 片头
v.cover("分布式 ID 与分布式锁", "一台机器能做的事，拆开以后怎么做",
        "拆成多台机器以后，自增主键和 synchronized 都不灵了。"
        "这一节讲雪花算法和号段模式，再讲 Redis 锁和 ZooKeeper 锁的坑。",
        ["🔢", "❄️", "🔒", "🔑"])

# ---------------------------------------------------------------- 2. 问题
s = v.scene("分库以后，订单号撞了", "问题")
s.say("订单表拆成了好几个库，自增主键各从一开始，两个库都发出了一零零一号订单，客服一查，查出两条。")
svc = s.add(Node(640, 200, "订单服务", "🧾", PURPLE, w=200, h=110, size=22), at=0.0)
d0 = s.add(Node(330, 430, "订单库 0", "🗄️", TEAL, w=200, h=110, size=22), at="好几个库")
d1 = s.add(Node(950, 430, "订单库 1", "🗄️", TEAL, w=200, h=110, size=22), at="好几个库")
s.add(Arrow(svc, d0, TEAL, "插入", curve=-0.1), at="自增主键")
s.add(Arrow(svc, d1, TEAL, "插入", curve=0.1), at="自增主键")
s.add(Text(330, 535, "id = 1001", 26, RED, bold=True), at="一零零一")
s.add(Text(950, 535, "id = 1001", 26, RED, bold=True), at="一零零一")
s.add(Bubble(640, 380, "查 1001，出来两条？", w=300, color=RED, tail=None), at="查出两条")
s.say("好的分布式 ID 要全局唯一，还要趋势递增，因为 MySQL 的 B 加树索引，顺序插入最快。")
s.add(Card(640, 590, 640, 60, "全局唯一 + 趋势递增 + 高可用", icon="🎯", color=GREEN, size=21), at="趋势递增")

# ---------------------------------------------------------------- 3. 比喻
s = v.scene("十家分店怎么发取餐号", "生活比喻")
s.say("十家分店的取餐号怎么不重复？第一种，印一串随机数，又长又乱，这是 U U I D。")
cards = [(330, 250, "印随机数：长、乱", "UUID", "🎲", AMBER, "随机数"),
         (950, 250, "都问总部要：总部一忙全卡住", "数据库自增 / Redis INCR", "☎️", RED, "问总部"),
         (330, 440, "总部一次发一沓号", "号段模式", "📦", BLUE, "一沓号"),
         (950, 440, "时间 + 店号 + 流水", "雪花算法", "❄️", GREEN, "店号")]
s.add(Card(*cards[0][:2], 520, 120, *cards[0][2:6], size=23, sub_size=19), at=cards[0][6])
s.say("第二种，每次打电话问总部要号，总部一占线，所有分店都开不了单。")
s.add(Card(*cards[1][:2], 520, 120, *cards[1][2:6], size=23, sub_size=19), at=cards[1][6])
s.say("第三种，总部一次发一沓号，用完再领。第四种，号码就是时间加店号加当天流水，各店自己发，谁也不用问。")
for x, y, t, sub, ic, col, at in cards[2:]:
    s.add(Card(x, y, 520, 120, t, sub, ic, col, size=23, sub_size=19), at=at)

# ---------------------------------------------------------------- 4. 号段模式
s = v.scene("号段模式：一次领一沓", "美团 Leaf-segment")
s.say("号段模式用一张表记着发到哪了。每台机器一次领一千个，在内存里自己发。")
db = s.add(Node(640, 220, "leaf_alloc 表", "🗄️", TEAL, w=240, h=120, sub="max_id += step", size=22), at="一张表")
a = s.add(Node(300, 450, "订单服务 A", "🧾", PURPLE, w=210, h=110, size=21), at="每台机器")
b = s.add(Node(980, 450, "订单服务 B", "🧾", PURPLE, w=210, h=110, size=21), at="每台机器")
s.add(Arrow(db, a, BLUE, "[1, 1000]", curve=-0.15), at="一千个")
s.add(Arrow(db, b, BLUE, "[1001, 2000]", curve=0.15), at="一千个")
s.say("为了不让最后一个号等数据库，Leaf 准备了两个缓冲区：当前号段用掉百分之十，就提前把下一段领好。用完直接切过去。")
s.add(Rect(170, 540, 130, 40, GREEN, radius=8, grow="right"), at="两个缓冲区")
s.add(Rect(310, 540, 130, 40, BLUE, radius=8, grow="right"), at="提前")
s.add(Text(235, 600, "当前段", 18, FG), at="两个缓冲区")
s.add(Text(375, 600, "预加载", 18, FG), at="提前")
s.say("演示里发二十五个号，只访问了四次数据库。代价是号连续，会暴露业务量。")
s.add(Card(980, 590, 420, 60, "25 个号，只访问数据库 4 次", icon="⚡", color=GREEN, size=20), at="四次")

# ---------------------------------------------------------------- 5. 雪花算法
s = v.scene("雪花算法：64 位怎么分", "Snowflake")
s.say("雪花算法不用问任何人。六十四位整数，最高的四十一位放毫秒时间戳，中间十位放机器号，最后十二位放序列号。")
bits = [(60, 76, DIM, "符号"), (136, 624, BLUE, "41 位时间戳"), (760, 200, PURPLE, "10 位机器号"),
        (960, 260, GREEN, "12 位序列号")]
ats = ["六十四位", "四十一位", "十位", "十二位"]
for (x, w, col, t), at in zip(bits, ats):
    s.add(Rect(x, 200, w - 6, 70, col, radius=10, grow="right"), at=at)
    s.add(Text(x + (w - 6) / 2, 235, t, 22, FG, bold=True), at=at)
s.say("时间戳在最高位，所以 I D 随时间递增。机器号保证不同机器不重复，序列号让同一毫秒能发四千零九十六个。")
s.add(Text(440, 300, "大约能用 69 年", 20, MUTED), at="随时间递增")
s.add(Text(860, 300, "最多 1024 台", 20, MUTED), at="机器号保证")
s.add(Text(1087, 300, "每毫秒 4096 个", 20, MUTED), at="四千零九十六")
s.say("同一毫秒连发三个，只有序列号在变。")
s.add(Code(130, 350, 1020, 200, '''
362387865612288  →  时间戳 1735776000000，机器 3，序列 0
362387865612289  →  时间戳 1735776000000，机器 3，序列 1
362387865612290  →  时间戳 1735776000000，机器 3，序列 2
362387869806592  →  时间戳 1735776000001，机器 3，序列 0
''', "text", "IdDemo 输出", size=19, type_speed=120), at="同一毫秒")

# ---------------------------------------------------------------- 6. 雪花的坑
s = v.scene("雪花算法的三个坑", "时钟 · 机器号 · 前端")
s.say("第一个坑是时钟回拨。校时把时钟往回拨，时间戳会重复。回拨几毫秒就等一等，回拨多了直接拒绝发号并报警。")
s.add(Card(240, 300, 380, 230, "时钟回拨", "回拨 ≤ 5 毫秒：等一等\n回拨太多：拒绝发号、报警", "⏪", RED,
           layout="col", size=26, sub_size=19), at="时钟回拨")
s.say("第二个坑是机器号重复，同一毫秒发出的 I D 会一模一样，所以要自动分配，比如用 ZooKeeper 的顺序节点。")
s.add(Card(640, 300, 380, 230, "机器号重复", "同一毫秒，ID 一模一样\n用 ZooKeeper 顺序节点分配", "👯", AMBER,
           layout="col", size=26, sub_size=19), at="机器号重复")
s.say("第三个坑在前端。雪花 I D 有十九位，J S 的数字只能精确到十六位左右，后几位会变。返回给前端时，一定要转成字符串。")
s.add(Card(1040, 300, 380, 230, "前端精度", "JS 只精确到约 16 位\nID 返回时转成字符串", "🖥️", BLUE,
           layout="col", size=26, sub_size=19), at="前端")
s.add(Text(640, 540, "…26125312  →  …26125300", 26, RED, mono=True), at="后几位会变")

# ---------------------------------------------------------------- 7. 锁：超卖
s = v.scene("分布式锁：先读再写就会超卖", "问题")
s.say("再看锁。部署了三台，synchronized 只锁得住自己。二十个人同时抢十件商品，先读库存再写回去，不加锁，卖出了二十件。")
s.add(Bars(120, 210, [("不加锁", 20, RED), ("加锁", 10, GREEN)], max_value=20, length=310, bar_h=36, gap=60,
           size=21, unit=" 件", label_w=110), at="卖出了二十件")
s.add(Text(390, 350, "库存只有 10 件", 22, AMBER, bold=True), at="不加锁")
s.say("但先别急着上锁。把检查和修改合成一条语句就行，比如条件更新，库存大于零才减一。还有唯一索引、Redis 的原子命令。")
code = s.add(Code(660, 170, 580, 180, '''
UPDATE stock SET n = n - 1
 WHERE sku = ? AND n > 0;
-- 影响 1 行：扣成功
-- 影响 0 行：卖完了
''', "sql", "不用锁：条件更新", size=19, type_speed=80), at="条件更新")
s.add(Card(950, 420, 580, 64, "唯一索引 · Redis 原子命令 · 状态机", icon="🧰", color=GREEN, size=20), at="唯一索引")
s.say("真正需要锁的，是没法合成一个原子操作的流程，比如定时任务只能一台跑。")
s.add(Card(640, 560, 680, 70, "需要锁：多步流程、定时任务只跑一台", icon="🔒", color=PURPLE, size=21), at="定时任务")

# ---------------------------------------------------------------- 8. Redis 锁的演进
s = v.scene("Redis 锁：一步步补坑", "SET NX PX → Lua → 看门狗 → Redisson")
s.say("Redis 锁一路在补坑。最早用 SET N X 再 EXPIRE，两条命令之间挂了，锁永远不过期。所以要用一条 SET N X P X。")
steps = [(150, "SETNX + EXPIRE", "不是原子的", RED, "SET N X 再"),
         (390, "SET NX PX", "一条命令", AMBER, "一条 SET"),
         (630, "令牌 + Lua 释放", "不误删别人的锁", AMBER, "令牌"),
         (870, "看门狗续期", "干多久锁多久", GREEN, "看门狗"),
         (1110, "Redisson", "全都做好了", GREEN, "Redisson")]
x, t, sub, col, at = steps[0]
s.add(Card(x, 260, 220, 110, t, sub, color=col, layout="col", size=20, sub_size=16), at=at)
x, t, sub, col, at = steps[1]
s.add(Card(x, 260, 220, 110, t, sub, color=col, layout="col", size=20, sub_size=16), at=at)
s.add(Arrow((262, 260), (278, 260), MUTED), at=at)
s.say("但锁过期以后，A 干完活直接删除，删掉的其实是 B 的锁。所以值里放一个唯一令牌，释放时用 Lua 脚本比对，是自己的才删。")
x, t, sub, col, at = steps[2]
s.add(Card(x, 260, 220, 110, t, sub, color=col, layout="col", size=20, sub_size=16), at=at)
s.add(Arrow((502, 260), (518, 260), MUTED), at=at)
s.add(Bubble(390, 420, "A 用 DEL 删掉了 B 的锁", w=330, color=RED, tail=None), at="删掉的其实是")
s.say("过期时间难定，所以加锁后起一个看门狗定期续期。Java 直接用 Redisson，注意别传租期，不然看门狗不启动。")
for x, t, sub, col, at in steps[3:]:
    s.add(Card(x, 260, 220, 110, t, sub, color=col, layout="col", size=20, sub_size=16), at=at)
    s.add(Arrow((x - 128, 260), (x - 112, 260), MUTED), at=at)
s.add(Card(990, 430, 420, 80, "lock(10, SECONDS) 传了租期", "看门狗就不工作了", icon="⚠️", color=RED, size=20,
           sub_size=17), at="别传租期")

# ---------------------------------------------------------------- 9. 代码 + 时间线
s = v.scene("看门狗的关键几行", "locks.py")
s.say("看 Python 版的看门狗。一个后台线程，每过过期时间的三分之一，就用 Lua 脚本续期。续期前也要确认锁还是自己的。")
code = s.add(Code(50, 125, 700, 330, '''
def _start_watchdog(self):
    def renew():
        # 每过 ttl 的三分之一续一次期
        while not self._stop.wait(self.ttl_ms / 3 / 1000):
            # Lua：锁还是自己的，才 PEXPIRE
            if not self.r.eval(RENEW_LUA, 1, self.key,
                               self.token, self.ttl_ms):
                return        # 锁已经不是自己的，别再续
    threading.Thread(target=renew, daemon=True).start()
''', "python", "Python · 看门狗", size=18, type_speed=90), at=0.0)
s.focus(code, [4], at="三分之一")
s.focus(code, [5, 6, 7], at="确认锁还是自己的")
s.say("演示里过期时间一秒，A 要干一秒半。没有看门狗，锁在第一秒就没了，B 趁机拿到锁。有看门狗，B 一直加锁失败，直到 A 干完正常释放。")
s.add(Card(1030, 200, 440, 120, "没有看门狗", "1.0 秒锁过期，1.2 秒 B 拿到锁\nA 和 B 同时在干活", "💥", RED,
           size=22, sub_size=17), at="没有看门狗")
s.add(Card(1030, 370, 440, 120, "有看门狗", "1.2 秒 B 加锁失败\n1.5 秒 A 干完，正常释放", "🐕", GREEN,
           size=22, sub_size=17), at="有看门狗")
s.say("进程挂了，没人续期，锁到点自动释放，不会锁死。")
s.add(Card(400, 540, 700, 64, "进程挂了 → 没人续期 → 锁自动过期", icon="⏱️", color=BLUE, size=20), at="自动释放")

# ---------------------------------------------------------------- 10. ZooKeeper 锁 + fencing token
s = v.scene("ZooKeeper 锁和栅栏令牌", "临时顺序节点 · fencing token")
s.say("ZooKeeper 锁用临时顺序节点。每个客户端建一个节点，序号最小的拿到锁，其他人只监听前一个节点。客户端挂了，会话断开，节点自动删除。")
zx = [200, 420, 640]
names = [("lock-0001", "A：拿到锁", GREEN), ("lock-0002", "B：监听 0001", AMBER), ("lock-0003", "C：监听 0002", AMBER)]
nodes = []
for x, (n, sub, col), at in zip(zx, names, ["临时顺序节点", "序号最小", "前一个节点"]):
    nodes.append(s.add(Card(x, 250, 200, 100, n, sub, color=col, layout="col", size=21, sub_size=16), at=at))
s.add(Arrow(nodes[1], nodes[0], MUTED, dashed=True), at="前一个节点")
s.add(Arrow(nodes[2], nodes[1], MUTED, dashed=True), at="前一个节点")
s.add(Card(420, 390, 620, 64, "会话断开 → 节点自动删除 → 锁释放", icon="🧹", color=BLUE, size=20), at="自动删除")
s.say("它是强一致的，不会像 Redis 主从切换那样丢锁，代价是更慢、更重。")
s.add(Card(1050, 250, 380, 100, "Redis 主从切换", "异步复制，可能丢锁", icon="⚠️", color=RED, size=21, sub_size=17),
      at="主从切换")
s.add(Card(1050, 390, 380, 100, "ZooKeeper", "强一致，但更慢更重", icon="🐘", color=GREEN, size=21, sub_size=17),
      at="更慢")
s.say("但任何带过期的锁，都挡不住进程长时间暂停。解法是栅栏令牌：每次发锁带一个递增编号，存储只接受更大的编号，旧锁的写入直接拒绝。ZooKeeper 的节点序号正好能用。")
s.add(Card(640, 560, 900, 80, "fencing token：B 用 34 写过了，A 拿着 33 来写 → 拒绝", icon="🚧", color=PURPLE, size=21),
      at="栅栏令牌")

# ---------------------------------------------------------------- 11. 怎么选
s = v.scene("怎么选", "一张表")
s.say("怎么选？主键用雪花算法，不放心时钟用号段模式，不当主键的用 U U I D。"
      "锁先问能不能合成原子操作；锁失效只是多算一遍，用 Redis 锁；锁失效数据会错，用 ZooKeeper 或 E T C D，再加数据库兜底。")
s.table(110, 140, [460, 600], ["场景", "选什么"], [
    ["订单号、大多数主键", "雪花算法（自动分配机器号）"],
    ["不放心机器时钟", "号段模式（Leaf、Tinyid）"],
    ["traceId、文件名、幂等键", "UUID"],
    ["能合成一个原子操作", "不用锁：条件更新、唯一索引"],
    ["锁失效只是多算一遍", "Redis 锁（Redisson）"],
    ["锁失效数据会错", "ZooKeeper / etcd + 数据库兜底"],
], ats=["雪花算法", "号段模式", "U U I D", "原子操作", "多算一遍", "数据会错"], row_h=62, size=20,
    highlight_col=None)

# ---------------------------------------------------------------- 12. 总结
s = v.scene("一句话总结", "5.6 小结")
s.say("总结：分布式 ID 首选雪花算法，管好时钟回拨和机器号，返回前端转字符串；不放心时钟就用号段模式。"
      "分布式锁先问需不需要；Redis 锁用 Redisson 别传租期；要正确性，靠 ZooKeeper 加栅栏令牌，或者数据库兜底。")
s.bullets(110, 190, [("❄️", "ID：雪花算法，管好时钟和机器号"), ("📦", "不放心时钟：号段模式"),
                     ("🔒", "锁：先问需不需要，Redisson 别传租期"), ("🚧", "要正确性：栅栏令牌或数据库兜底")],
          ats=["雪花算法", "号段模式", "先问需不需要", "要正确性"], size=27, gap=90, max_w=740)
s.add(Emoji(1070, 370, "🔑", 160, float_amp=6), at=0.1)

if __name__ == "__main__":
    v.main("../ch05-06-distributed-id-lock.mp4")
