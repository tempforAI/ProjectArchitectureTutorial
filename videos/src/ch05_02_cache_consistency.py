"""
第 5 章第 2 节视频：缓存一致性

预览：python ch05_02_cache_consistency.py --preview /tmp/p.png
生成：python ch05_02_cache_consistency.py ../ch05-02-cache-consistency.mp4
"""
from explainer import *

v = Video("第 5 章 · 分布式系统的核心问题", "5.2 缓存一致性", accent=RED, accent2=AMBER)


def stage(s, a_sub: str, at_nodes):
    """搭一个固定的舞台：左边写请求 A，右边读请求 B，中间上面是缓存，下面是数据库"""
    a = s.add(Node(150, 360, "写请求 A", "✍️", RED, w=180, h=130, sub=a_sub), at=at_nodes)
    b = s.add(Node(1130, 360, "读请求 B", "👀", BLUE, w=180, h=130, sub="看商品价格"), at=at_nodes)
    c = s.add(Card(640, 235, 230, 100, "缓存", "门口的小黑板", "📋", AMBER, size=24, sub_size=17), at=at_nodes)
    d = s.add(Card(640, 495, 230, 100, "数据库", "后厨的账本", "📒", TEAL, size=24, sub_size=17), at=at_nodes)
    return a, b, c, d


def value(s, x, y, text, color, at):
    return s.add(Text(x, y, text, 24, color, bold=True), at=at)


# ---------------------------------------------------------------- 1. 片头
v.cover("缓存一致性", "先删缓存，还是先改数据库？",
        "上一节说，选了可用性，就要想办法让数据最终一致。缓存就是最常见的例子：同一个价格，数据库里一份，Redis 里一份。这一节讲怎么让它们对得上。",
        ["📒", "📋", "⏱️", "🔁"])

# ---------------------------------------------------------------- 2. 比喻
s = v.scene("账本和门口的小黑板", "生活比喻")
s.say("餐厅门口有块小黑板，抄着每道菜的价格，客人看黑板点菜，不用每次都去后厨翻账本。")
book = s.add(Node(260, 320, "账本", "📒", TEAL, w=200, h=150, sub="后厨 · 以它为准"), at="账本")
board = s.add(Node(1020, 320, "小黑板", "📋", AMBER, w=200, h=150, sub="门口 · 看起来快"), at="小黑板")
cp = s.add(Arrow(book, board, MUTED, "抄一份", dashed=True), at="抄着")
s.add(Flow(cp, AMBER, count=2, speed=0.4, icon="✏️", size=7), at="抄着")
s.add(Emoji(1180, 470, "🧑", 64, float_amp=3), at="客人")
s.say("老板要把红烧肉从一百改成两百。先擦黑板，还是先改账本？改的同时，要是正好有服务员在抄价格呢？")
s.add(Bubble(640, 165, "红烧肉：100 → 200", w=300, color=RED, icon="🍖"), at="红烧肉")
s.add(Text(640, 490, "先擦黑板？先改账本？有人正在抄？", 28, AMBER, bold=True), at="先擦黑板")
s.say("根本原因只有一句话：Redis 和 MySQL 是两个系统，没法放进同一个事务。改数据库和动缓存，永远是两步。")
s.add(Card(640, 575, 640, 70, "两个系统，两步操作，中间会插进别人", icon="⚠️", color=RED, size=23), at="根本原因")

# ---------------------------------------------------------------- 3. 两类问题
s = v.scene("先分清：扛不住 和 对不上", "复习 4.1")
s.say("缓存的问题分两类。穿透、击穿、雪崩，是扛不住的问题，缓存没挡住流量，数据库被压垮，四点一节已经讲过。")
s.add(Panel(330, 370, 540, 430, "扛不住 · 4.1 讲过", BLUE), at=0.0)
s.add(Card(330, 250, 440, 80, "穿透", "查不存在的数据 · 空值 / 布隆过滤器", "🕳️", BLUE, size=22, sub_size=17),
      at="穿透")
s.add(Card(330, 360, 440, 80, "击穿", "热点 key 过期 · 互斥锁 / 逻辑过期", "🎯", BLUE, size=22, sub_size=17),
      at="击穿")
s.add(Card(330, 470, 440, 80, "雪崩", "大量 key 同时过期 · 随机 TTL / 降级", "🏔️", BLUE, size=22, sub_size=17),
      at="雪崩")
s.say("这一节讲另一类：对不上。数据库改了，缓存还是旧的。它的本质，是同一份数据有两个副本。")
p2 = s.add(Panel(950, 370, 540, 430, "对不上 · 本节", RED), at="对不上")
s.add(Emoji(950, 300, "🤔", 100, float_amp=4), at="对不上")
s.add(Text(950, 420, "数据库 = 200", 28, TEAL, bold=True), at="数据库改了")
s.add(Text(950, 470, "缓存 = 100", 28, RED, bold=True), at="缓存还是旧的")
s.add(Pulse(p2, RED, duration=3), at="两个副本")

# ---------------------------------------------------------------- 4. 先删缓存再改库
s = v.scene("先删缓存，再改数据库", "会出事")
s.say("先看先删缓存，再改数据库。写请求 A 先把缓存删了，然后开始改数据库，写库比较慢。")
a, b, c, d = stage(s, "改成 200", 0.0)
cv = value(s, 640, 160, "100", AMBER, 0.0)
dv = value(s, 640, 575, "100", TEAL, 0.0)
s.add(Arrow(a, c, RED, "① 删缓存"), at="删了")
s.hide(cv, at="删了")
cv2 = value(s, 640, 160, "（空）", MUTED, "删了")
a5 = s.add(Arrow(a, d, RED, "④ 改库，慢"), at="开始改数据库")
s.add(Flow(a5, RED, count=1, speed=0.25), at="开始改数据库")
s.say("就在这时，读请求 B 来了：缓存没命中，去数据库读到旧值一百，又把一百写回了缓存。")
s.add(Arrow(b, c, BLUE, "② 没命中"), at="没命中")
s.add(Arrow(b, d, BLUE, "③ 读到 100"), at="读到旧值")
s.hide(cv2, at="写回了")
s.add(Arrow(d, c, AMBER, "写回 100", curve=0.35), at="写回了")
value(s, 640, 160, "100（旧）", RED, "写回了")
s.say("等 A 终于改完，数据库是两百，缓存却是一百，而且会一直错到缓存过期。写库慢、读库快，这种情况非常容易撞上。")
s.hide(dv, at="终于改完")
value(s, 640, 575, "200", TEAL, "终于改完")
s.add(Mark(870, 160, ok=False, size=50), at="缓存却是一百")
s.add(Bubble(1130, 525, "写慢读快，很容易撞上", w=270, color=RED), at="非常容易")

# ---------------------------------------------------------------- 5. 先改库再删缓存
s = v.scene("先改数据库，再删缓存", "推荐做法")
s.say("推荐的做法是反过来：先改数据库，再删缓存。读请求最多读到一小会儿旧值，删完缓存，下次读就是新的。")
a, b, c, d = stage(s, "改成 200", 0.0)
g1 = [s.add(Arrow(a, d, GREEN, "① 改成 200"), at="先改数据库"),
      s.add(Arrow(a, c, GREEN, "② 删缓存"), at="再删缓存"),
      s.add(Arrow(b, c, BLUE, "读到 200"), at="下次读"),
      s.add(Mark(870, 360, ok=True, size=56), at="下次读")]
s.say("它只有一个极端情况：缓存刚好过期，B 读到旧值后被卡住了；这期间 A 改完库、删完缓存，B 才把旧值写回去。")
for el in g1:
    s.hide(el, at="极端情况")
s.add(Arrow(b, d, BLUE, "① 读到 100"), at="读到旧值")
s.add(Emoji(1130, 230, "💤", 56, float_amp=5), at="被卡住")
s.add(Arrow(a, d, GREEN, "② 改成 200"), at="改完库")
s.add(Arrow(a, c, GREEN, "③ 删缓存"), at="删完缓存")
s.add(Arrow(b, c, RED, "④ 迟到的 100"), at="写回去")
s.add(Mark(870, 160, ok=False, size=50), at="写回去")
s.say("这要缓存刚好为空、读比写还慢，几件事同时发生，所以概率很低。再加上过期时间兜底，大多数业务都能接受。")
s.add(Card(1000, 580, 380, 64, "概率很低 + 过期时间兜底", icon="🛡️", color=GREEN, size=22), at="概率很低")

# ---------------------------------------------------------------- 6. 四种顺序汇总
s = v.scene("四种更新顺序，一张表看清", "对比")
s.say("把四种顺序放在一起。先改库再更新缓存，两个写请求会互相覆盖。先更新缓存再改库更糟，改库失败时缓存里是假数据。"
      "先删缓存再改库，读写一并发就出事。只有先改库再删缓存，出事概率最低。")
s.table(90, 140, [330, 230, 210, 330], ["更新顺序", "出事的组合", "概率", "结论"], [
    ["先改库，再更新缓存", "写 + 写", "中", "❌"],
    ["先更新缓存，再改库", "写 + 写，改库失败", "中", "❌"],
    ["先删缓存，再改库", "读 + 写", "高", "❌"],
    ["先改库，再删缓存", "读 + 写，且读比写慢", "很低", "✅"],
], ats=["两个写请求", "更糟", "读写一并发", "出事概率最低"], row_h=66, size=22, highlight_col=None)
s.say("结论：默认就用先改数据库、再删缓存，再给缓存设过期时间兜底。下面讲的，都是在它上面打补丁。")
s.add(Pulse((640, 438, 555, 33), GREEN, pad=4, duration=4), at="默认就用")
s.add(Text(640, 540, "默认：先改数据库 → 再删缓存 → 过期时间兜底", 28, GREEN, bold=True), at="默认就用")

# ---------------------------------------------------------------- 7. 延迟双删
s = v.scene("补丁一：延迟双删", "再删一次")
s.say("补丁一叫延迟双删。改库、删缓存之后，问题是有人在你删完之后，又把旧值写了回去。那就过一会儿再删一次。")
s.add(Line(90, 330, 1190, 330, MUTED, 3), at=0.05)
s.add(Text(1190, 360, "时间", 18, MUTED), at=0.05)
ev = [(150, "改库", GREEN, "改库"), (330, "删缓存", GREEN, "删完之后"), (640, "B 写回旧值", RED, "写了回去"),
      (1000, "再删一次", GREEN, "再删一次")]
for x, label, col, at in ev:
    s.add(Rect(x - 5, 310, 10, 40, col, radius=4, grow="none"), at=at)
    s.add(Card(x, 240, 180, 64, label, color=col, size=21), at=at)
s.say("延迟多久？要大于一个读请求从读数据库到写回缓存的时间，读从库的话还要加上主从延迟，一般取五百毫秒到一秒。")
s.add(Arrow((330, 430), (1000, 430), AMBER, "延迟 500 毫秒到 1 秒", both=True), at="延迟多久")
s.add(Text(640, 520, "延迟 > 读请求耗时 + 主从复制延迟", 28, AMBER, bold=True), at="主从延迟")

# ---------------------------------------------------------------- 8. 代码
s = v.scene("延迟双删：别在请求线程里 sleep", "ProductService.java")
s.say("代码要注意一点：第二次删除要交给后台线程，千万别在用户的请求里睡五百毫秒。")
code = s.add(Code(50, 125, 760, 430, '''
private final ScheduledExecutorService delay =
        Executors.newScheduledThreadPool(2);

public void updatePrice(long id, BigDecimal price) {
    productMapper.updatePrice(id, price);  // 1. 改数据库
    redis.delete(key(id));                  // 2. 删缓存
    // 3. 500 毫秒后再删一次，交给后台线程
    delay.schedule(() -> redis.delete(key(id)),
                   500, TimeUnit.MILLISECONDS);
}
''', "java", "Java · 延迟双删", size=18, type_speed=80), at=0.0)
s.focus(code, [5, 6], at="第二次删除")
s.add(Card(1030, 230, 380, 90, "Thread.sleep(500)", "用户白等半秒，线程被占住", icon="❌", color=RED, size=22, sub_size=17),
      at="千万别")
s.say("后台线程的任务在内存里，应用重启就丢了。要求更高，可以用 RocketMQ 的延迟消息，或者干脆用下一个补丁。")
s.focus(code, [8, 9], at="后台线程")
s.add(Card(1030, 380, 380, 90, "延迟任务 / 延迟消息", "RocketMQ 原生支持延迟消息", icon="✅", color=GREEN, size=22,
           sub_size=17), at="RocketMQ")
s.add(Text(1030, 500, "Python 版：asyncio.create_task", 19, MUTED), at="下一个补丁")

# ---------------------------------------------------------------- 9. binlog
s = v.scene("补丁二：订阅 binlog 删缓存", "Canal / Debezium")
s.say("线上最常见的不一致，其实是删缓存失败了。最稳的办法是订阅 binlog：业务服务只管改数据库，MySQL 会把每次变更写进 binlog。")
app = s.add(Node(150, 230, "业务服务", "🧑‍💻", BLUE, w=170, h=120, size=21), at="业务服务")
db = s.add(Node(470, 230, "MySQL", "🐬", TEAL, w=170, h=120, size=21), at="MySQL")
a1 = s.add(Arrow(app, db, BLUE, "只改库"), at="只管改数据库")
s.add(Flow(a1, BLUE, count=2, speed=0.5), at="只管改数据库")
s.say("Canal 把自己伪装成 MySQL 的从库，拿到 binlog，投递到 Kafka，再由清理服务去删缓存。")
cn = s.add(Node(790, 230, "Canal", "🛰️", PURPLE, w=170, h=120, size=21), at="Canal")
kf = s.add(Node(1110, 230, "Kafka", "📨", AMBER, w=170, h=120, size=21), at="Kafka")
cl = s.add(Node(1110, 480, "清理服务", "🧹", GREEN, w=170, h=120, size=21), at="清理服务")
rd = s.add(Node(790, 480, "Redis", "🟥", RED, w=170, h=120, size=21), at="删缓存")
a2 = s.add(Arrow(db, cn, TEAL, "binlog"), at="伪装成")
a3 = s.add(Arrow(cn, kf, PURPLE, "变更"), at="投递到")
a4 = s.add(Arrow(kf, cl, AMBER, "消费"), at="清理服务")
a5 = s.add(Arrow(cl, rd, GREEN, "DEL"), at="删缓存")
for ar, col in [(a2, TEAL), (a3, PURPLE), (a4, AMBER), (a5, GREEN)]:
    s.add(Flow(ar, col, count=2, speed=0.5), at="删缓存")
s.say("删除失败就不确认消息，过一会儿自动重投。不管哪里改了数据库，哪怕是手工执行的 SQL，缓存都不会漏删。")
s.add(Arrow(rd, kf, RED, "失败：不确认，自动重投", dashed=True, curve=0.15), at="不确认消息")
s.add(Card(320, 440, 460, 80, "不会漏删：手工 SQL、批量脚本也算", icon="🔒", color=GREEN, size=21), at="不会漏删")
s.say("同类工具还有 Debezium，和 Flink CDC。代价是多维护一套组件，还有几十毫秒到一两秒的延迟。")
s.add(Card(320, 550, 460, 70, "同类：Debezium · Flink CDC", icon="🧰", color=PURPLE, size=21), at="Debezium")

# ---------------------------------------------------------------- 10. 决策树
s = v.scene("怎么选", "决策树")
s.say("最后怎么选？读到旧值会造成损失吗？会，就别缓存，或者关键操作以数据库为准。不会，能接受错几分钟，只设过期时间就行。"
      "不能接受，就先改库再删缓存；改这张表的地方很多，就上 binlog 订阅。")
s.tree({
    "q1": (560, 165, "读到旧值会造成损失吗？", "q"),
    "a1": (230, 295, "不缓存，以数据库为准", "x"),
    "q2": (850, 295, "能接受错几分钟吗？", "q"),
    "a2": (620, 430, "只设过期时间", "a"),
    "q3": (1030, 430, "改这张表的地方多吗？", "q"),
    "a3": (880, 565, "先改库再删 + TTL", "a"),
    "a4": (1120, 565, "订阅 binlog", "a"),
}, [("q1", "a1", "会"), ("q1", "q2", "不会"), ("q2", "a2", "能"), ("q2", "q3", "不能"),
    ("q3", "a3", "少"), ("q3", "a4", "多")],
    ats=["造成损失", "别缓存", "错几分钟", "只设过期时间", "改这张表", "先改库再删缓存", "binlog 订阅"],
    w=230, h=60, size=18)
s.say("另外，回填缓存读的是从库，就再加延迟双删；有本地缓存，就广播失效。")
s.add(Card(230, 470, 360, 120, "读从库？加延迟双删", "有本地缓存？广播失效", "🧩", AMBER, size=22, sub_size=18),
      at="从库")

# ---------------------------------------------------------------- 11. 总结
s = v.scene("一句话总结", "5.2 小结")
s.say("总结：默认先改数据库，再删缓存，过期时间兜底。极端情况用延迟双删，删除失败要重试，改的地方多就订阅 binlog。"
      "最后别忘了对账，涉及钱的操作永远以数据库为准。")
s.bullets(110, 190, [("✅", "先改数据库，再删缓存，过期时间兜底"), ("⏱️", "极端情况：延迟双删，交给后台"),
                     ("🔁", "删除失败要重试；改的地方多，订阅 binlog"), ("🧾", "对账兜底；涉及钱，以数据库为准")],
          ats=["默认", "延迟双删", "订阅 binlog", "对账"], size=27, gap=90, max_w=700)
s.add(Emoji(1060, 370, "🛡️", 160, float_amp=6), at=0.1)

if __name__ == "__main__":
    v.main("../ch05-02-cache-consistency.mp4")
