"""
4.1 Redis 视频（约 7 分钟）

对应正文：chapters/04-tools/01-redis.md
对应代码：code/04-tools/redis/（代码面板里的 Python、Java、Lua 都摘自这里）

预览排版：python ch04_01_redis.py --preview /tmp/redis.png
正式生成：python ch04_01_redis.py ../ch04-01-redis.mp4
"""
from __future__ import annotations

from explainer import (AMBER, BLUE, DIM, FG, GREEN, MUTED, PURPLE, RED, TEAL, Arrow, Bars, Bubble, Card, Code,
                       Counter, Emoji, Flow, Line, Mark, Node, Panel, Pulse, Rect, Text, Video)

v = Video("第 4 章 · 常用工具", "4.1 Redis", accent=RED, accent2=PURPLE)

# ---------------------------------------------------------------------------
# 片头
# ---------------------------------------------------------------------------
v.cover("Redis", "缓存、计数器、分布式锁、排行榜",
        "这一节讲 redis：它为什么快，什么时候该用，以及缓存、秒杀、分布式锁、限流这些常见用法。",
        ["🧄", "⚡", "🔒", "🏆"])

# ---------------------------------------------------------------------------
# 1. 备菜台
# ---------------------------------------------------------------------------
s = v.scene("Redis 是什么", "饭馆后厨的备菜台")
s.say("想象饭馆后厨。仓库在地下室，什么都有，但每次都要下楼翻找，很慢。这就是数据库。")
chef = s.add(Card(560, 255, 220, 150, "厨师 = 你的程序", sub="应用", icon="👨‍🍳", color=BLUE, layout="col", size=21, sub_size=16), at="后厨")
store = s.add(Card(1060, 255, 220, 150, "仓库 = 数据库", sub="硬盘，什么都有", icon="🏚️", color=AMBER, layout="col", size=21, sub_size=16), at="仓库")
slow = s.add(Arrow(chef, store, AMBER, label="下楼翻找，慢", curve=-0.12), at="下楼")
s.add(Flow(slow, AMBER, count=1, speed=0.22, icon="🐢", size=7), at="很慢")

s.say("备菜台就在灶台旁，常用的葱姜蒜伸手就拿，但台面很小。这就是 redis，数据放在内存里。")
board = s.add(Card(170, 255, 220, 150, "备菜台 = Redis", sub="内存，放不下全部", icon="🧄", color=GREEN, layout="col", size=21, sub_size=16),
              at="备菜台")
fast = s.add(Arrow(chef, board, GREEN, label="伸手就拿", curve=0.12), at="伸手")
s.add(Flow(fast, GREEN, count=2, speed=1.3, icon="⚡", size=7), at="伸手就拿")

s.say("redis 是键值数据库，像储物柜：柜子号是键，东西是值。SET 放进去，GET 取出来。")
s.add(Emoji(150, 470, "🗄️", 80, float_amp=3), at="储物柜")
kv = s.add(Code(250, 410, 820, 130, '''
SET  user:1001:name  "小明"     # 往 1001 号柜子里放「小明」
GET  user:1001:name             # 从 1001 号柜子里取出来 → "小明"
''', "bash", "redis-cli", size=19, type_speed=45), at="键值数据库")
s.focus(kv, [1], at="SET")
s.focus(kv, [2], at="GET")

# ---------------------------------------------------------------------------
# 2. 为什么快
# ---------------------------------------------------------------------------
s = v.scene("Redis 为什么快", "内存 vs 磁盘")
s.say("为什么快？第一，数据在内存里。redis 查询不到一毫秒，mysql 要几毫秒，复杂查询差上百倍。")
s.add(Text(60, 160, "一次查询要多久（毫秒）", 22, MUTED, align="left"), at="第一")
s.add(Bars(60, 215, [("Redis 查询", 0.5, GREEN), ("MySQL 简单查询", 5, AMBER), ("MySQL 复杂查询", 50, RED)],
           length=330, bar_h=40, gap=66, size=20, unit=" ms", label_w=190), at="redis 查询")

s.say("如果把读内存比作一秒，读固态硬盘要十七分钟，一次数据库查询要三小时到一天。")
s.add(Text(960, 160, "如果读内存是 1 秒……", 22, AMBER, bold=True), at="比作")
for i, (t, ic, c, w) in enumerate([("读内存：1 秒", "⚡", GREEN, "读内存"), ("读固态硬盘：约 17 分钟", "💽", AMBER, "固态硬盘"),
                                   ("一次数据库查询：3 小时到 1 天", "🐢", RED, "数据库查询")]):
    s.add(Card(960, 220 + i * 70, 480, 58, t, icon=ic, color=c, size=21, layout="row"), at=w)

s.say("第二，它简单：单线程执行命令，不用抢锅；多路复用，一个服务员盯几十张桌；不支持复杂查询，少做事所以快。")
s.add(Card(240, 530, 370, 96, "单线程执行命令", sub="一个厨师按顺序做，不抢锅", icon="👨‍🍳", color=BLUE, size=22,
           sub_size=17), at="单线程")
s.add(Card(640, 530, 370, 96, "I/O 多路复用", sub="一个服务员盯几十张桌", icon="🧑‍💼", color=PURPLE, size=22,
           sub_size=17), at="多路复用")
s.add(Card(1040, 530, 370, 96, "少做事", sub="不支持复杂 SQL、多表关联", icon="🪶", color=TEAL, size=22,
           sub_size=17), at="少做事")

# ---------------------------------------------------------------------------
# 3. 数据结构
# ---------------------------------------------------------------------------
s = v.scene("五种数据结构", "不同的容器，干不同的事")
s.say("redis 有五种常用容器。String 一个柜子放一件东西，做缓存、计数器和锁；Hash 是抽屉柜，积分这种字段能单独加。")
ds = [("String 字符串", "缓存对象、计数器、分布式锁", "🔑", BLUE, 250, 200, "String"),
      ("Hash 哈希", "对象的字段单独改：积分 +10", "🗃️", TEAL, 640, 200, "Hash"),
      ("List 列表", "排队：最新消息、简单队列", "🚶", AMBER, 1030, 200, "List"),
      ("Set 集合", "不重复名单：点赞去重、共同好友", "🎯", PURPLE, 445, 345, "Set"),
      ("Sorted Set 有序集合", "自动按分数排序：排行榜", "🏆", RED, 835, 345, "Sorted")]
for t, sub, ic, c, x, y, w in ds[:2]:
    s.add(Card(x, y, 370, 110, t, sub=sub, icon=ic, color=c, size=23, sub_size=17), at=w)

s.say("List 是排队的队伍；Set 是不重复的名单，适合点赞去重；Sorted Set 按分数自动排序，天生就是排行榜。")
for t, sub, ic, c, x, y, w in ds[2:]:
    s.add(Card(x, y, 370, 110, t, sub=sub, icon=ic, color=c, size=23, sub_size=17), at=w)

s.say("另外还有专门做签到、统计访客、查附近门店的结构，和消息流 Stream。")
for i, (t, ic, w) in enumerate([("Bitmap 签到", "📅", "签到"), ("HyperLogLog 访客数", "👣", "访客"),
                                ("Geo 附近门店", "📍", "附近"), ("Stream 消息流", "📨", "Stream")]):
    s.add(Card(185 + i * 303, 510, 280, 64, t, icon=ic, color=DIM, size=19), at=w)

# ---------------------------------------------------------------------------
# 4. 什么时候引入
# ---------------------------------------------------------------------------
s = v.scene("什么时候引入 Redis", "先查原因，再决定")
s.say("什么时候引入？先查原因：SQL 和索引有问题，就先优化 SQL。没问题，再看是不是读多写少，不是的话缓存帮助不大。是，再问能否接受短暂不一致：不能，只缓存不变的数据；能，单实例小数据用本地缓存，多实例才引入 redis。")
s.tree({"q1": (600, 160, "SQL、索引有问题吗？", "q"),
        "c": (1000, 265, "先优化 SQL 和索引", "x"),
        "q2": (420, 265, "读多写少？读写比 > 10:1", "q"),
        "e": (165, 375, "缓存帮助不大", "x"),
        "q3": (560, 375, "能接受短暂不一致？", "q"),
        "g": (250, 490, "只缓存不变的数据", "x"),
        "l": (575, 490, "单实例小数据：本地缓存", "a"),
        "r": (900, 490, "多实例：引入 Redis", "a")},
       [("q1", "c", "有"), ("q1", "q2", "没有"), ("q2", "e", "否"), ("q2", "q3", "是"), ("q3", "g", "不能"),
        ("q3", "l", "能"), ("q3", "r", "能")],
       order=["q1", "c", "q2", "e", "q3", "g", "l", "r"],
       ats=["先查原因", "先优化", "读多写少", "帮助不大", "短暂不一致", "只缓存不变", "本地缓存", "多实例"],
       w=250, h=60, size=18)

s.say("量很小、余额这种强一致数据、没人维护，都别急着引入。")
s.add(Bubble(1075, 385, "别急着引入：\n量很小、强一致的余额\n没人维护", w=320, color=RED, size=19, tail=None, icon="🚫"),
      at="别急着")

# ---------------------------------------------------------------------------
# 5. Cache-Aside 读
# ---------------------------------------------------------------------------
s = v.scene("Cache-Aside：读", "旁路缓存，九成项目都在用")
s.say("最常用的模式叫 Cache Aside，旁路缓存。读数据先查 redis，查到叫命中，直接返回，不到一毫秒。")
app = s.add(Node(200, 345, "应用", "🧑‍💻", BLUE, w=170, h=130), at="Cache")
rd = s.add(Node(760, 180, "Redis", "⚡", RED, w=170, h=130), at="先查 redis")
db = s.add(Node(760, 500, "MySQL", "🗄️", AMBER, w=170, h=130), at="Cache")
q1 = s.add(Arrow(app, rd, BLUE, label="① 查缓存", curve=-0.12), at="先查 redis")
s.add(Flow(q1, BLUE, once=True, speed=0.9, icon="📨", size=7), at="先查 redis")
hit = s.add(Arrow(rd, app, GREEN, label="② 命中，直接返回", curve=-0.12), at="命中")
s.add(Flow(hit, GREEN, once=True, speed=0.9, icon="📦", size=7), at="直接返回")
s.add(Text(1070, 180, "命中：< 1 毫秒", 26, GREEN, bold=True), at="不到一毫秒")

s.say("没查到叫未命中，就去数据库查，演示里要两百毫秒；再把结果写回 redis，设上过期时间，下一个人就能命中。")
s.add(Flow(q1, BLUE, once=True, speed=0.9, icon="📨", size=7), at="没查到")
s.add(Mark(855, 115, False, 36), at="未命中")
q3 = s.add(Arrow(app, db, AMBER, label="③ 未命中，查数据库", curve=0.12), at="去数据库查")
s.add(Flow(q3, AMBER, once=True, speed=0.5, icon="🐢", size=7), at="去数据库查")
back = s.add(Arrow(db, app, AMBER, curve=0.12), at="两百毫秒")
s.add(Flow(back, AMBER, once=True, speed=0.9, icon="📦", size=7), at="两百毫秒")
wb = s.add(Arrow(app, rd, PURPLE, label="④ 写回缓存 + 过期时间", curve=0.35, dashed=True), at="写回")
s.add(Flow(wb, PURPLE, once=True, speed=0.8, icon="📦", size=7), at="写回")
s.add(Text(1070, 500, "未命中：约 200 毫秒", 26, AMBER, bold=True), at="两百毫秒")


# ---------------------------------------------------------------------------
# 6. 写：先改库再删缓存
# ---------------------------------------------------------------------------
s = v.scene("Cache-Aside：写", "先改数据库，再删缓存")
s.say("写数据的标准答案：先改数据库，再删缓存。是删，不是更新，因为并发更新可能顺序错乱。")
rule = s.add(Card(640, 330, 820, 120, "写：先改数据库 → 再删缓存", sub="删除，而不是更新缓存", icon="✍️", color=GREEN,
                  size=32, sub_size=22), at="标准答案")


def lane(y: int, label: str, at: str) -> None:
    s.add(Text(60, y, label, 19, MUTED, align="left"), at=at)
    s.add(Line(200, y, 1220, y, DIM, 2, dashed=True), at=at)


def step(x: int, y: int, text: str, color, at: str, w: int = 190) -> None:
    s.add(Card(x, y, w, 46, text, color=color, size=18, radius=12), at=at)


s.say("反过来会怎样？A 先删缓存，还没改完数据库，B 来读，缓存空了，读到旧值十又写回去。结果数据库二十，缓存十，一直错到过期。")
s.hide(rule, at=0.0)
s.add(Text(60, 150, "反过来：先删缓存，再改数据库", 22, RED, align="left", bold=True), at="反过来")
lane(200, "请求 A 改价", "A 先删")
lane(262, "请求 B 读价", "B 来读")
step(310, 200, "删缓存", RED, "先删缓存")
step(1080, 200, "改数据库 = 20", RED, "还没改完")
step(470, 262, "查缓存：空", AMBER, "缓存空了")
step(680, 262, "读库：旧值 10", AMBER, "旧值十")
step(890, 262, "写缓存 = 10", AMBER, "又写回去")
s.add(Card(640, 330, 760, 50, "结果：数据库 20，缓存 10，一直错到过期", icon="❌", color=RED, size=21), at="结果")

s.say("反之先改库再删缓存，B 最多读到一小会儿旧值，删完再读就是新值，再加过期时间兜底。")
s.add(Text(60, 400, "正确：先改数据库，再删缓存", 22, GREEN, align="left", bold=True), at="先改库")
lane(450, "请求 A 改价", "先改库")
lane(512, "请求 B 读价", "B 最多")
step(320, 450, "改数据库 = 20", GREEN, "先改库")
step(560, 450, "删缓存", GREEN, "再删缓存")
step(440, 512, "读到旧值 10（一小会儿）", AMBER, "一小会儿", w=250)
step(820, 512, "再读：新值 20", GREEN, "删完再读")
s.add(Card(640, 580, 760, 50, "最多错一小会儿，再加过期时间兜底", icon="✅", color=GREEN, size=21), at="兜底")

# ---------------------------------------------------------------------------
# 7. 穿透
# ---------------------------------------------------------------------------
s = v.scene("缓存穿透", "查一个根本不存在的东西")
s.say("三大问题之一，穿透：有人用不存在的 id 狂刷，缓存永远没有，每次都打到数据库。")
bad = s.add(Emoji(130, 280, "😈", 80, float_amp=4), at="有人")
rd = s.add(Node(480, 280, "Redis", "⚡", RED, w=170, h=130), at="缓存永远")
db = s.add(Node(830, 280, "数据库", "🗄️", AMBER, w=170, h=130), at="打到数据库")
a1 = s.add(Arrow(bad, rd, RED, label="id = -1、-2、-3……"), at="不存在的 id")
s.add(Flow(a1, RED, count=4, speed=0.9, label="?"), at="狂刷")
s.add(Mark(480, 160, False, 34), at="永远没有")
a2 = s.add(Arrow(rd, db, RED, label="每次都穿过去"), at="每次都打到")
s.add(Flow(a2, RED, count=4, speed=0.9), at="每次都打到")
s.add(Text(1080, 240, "数据库被查", 21, MUTED), at="每次都打到")
s.add(Counter(1080, 285, 0, 1000, "{:.0f} 次", size=42, color=RED, duration=6), at="每次都打到")

s.say("解法一，查不到也缓存一个空值，一分钟过期；解法二，用布隆过滤器当门卫，它说没有就一定没有。")
s.add(Card(330, 490, 540, 110, "解法一：缓存空值", sub="查不到也存 __NULL__，60 秒过期", icon="📭", color=GREEN, size=24,
           sub_size=18), at="解法一")
s.add(Card(950, 490, 540, 110, "解法二：布隆过滤器", sub="门卫：说没有，就一定没有", icon="💂", color=GREEN, size=24,
           sub_size=18), at="解法二")

# ---------------------------------------------------------------------------
# 8. 击穿（Python 互斥锁）
# ---------------------------------------------------------------------------
s = v.scene("缓存击穿", "热点 key 刚好过期")
s.say("第二是击穿：一个最火的 key 刚好过期，一百个请求一起冲向数据库。")
hot = s.add(Text(270, 150, "热点 key 刚好过期", 22, AMBER, bold=True), at="刚好过期")
for i in range(5):
    s.add(Emoji(90 + i * 90, 215, ["🙋", "🙋‍♂️", "🧑", "🙋‍♀️", "👩"][i], 50), at="一百个请求")
crowd = Arrow((270, 255), (270, 405), RED, width=4)
s.add(crowd, at="一起冲向")
storm = s.add(Flow(crowd, RED, count=7, speed=1.4), at="一起冲向")
s.add(Node(270, 470, "数据库", "🗄️", AMBER, w=170, h=110), at="数据库")
c100 = s.add(Counter(270, 575, 0, 100, "数据库被查 {:.0f} 次", size=30, color=RED, duration=2), at="冲向数据库")

s.say("解法是互斥锁：只让抢到锁的那个去查库，其他人等一下再看缓存。python 里用 SET 加 NX 和 PX 抢锁。")
code = s.add(Code(540, 128, 700, 470, '''
lock_key = f"lock:{key}"
lock_value = str(uuid.uuid4())
for _ in range(60):  # 最多等大约 3 秒
    got_lock = await r.set(lock_key, lock_value, nx=True, px=LOCK_TTL_MS)
    if got_lock:
        try:
            # 拿到锁之后再查一次缓存：可能别人已经填好了
            cached = await r.get(key)
            if cached is not None:
                return json.loads(cached), "cache"
            product = await db.find_product(pid)  # 慢查询，200ms
            await save_to_cache(key, product)
            return product, "db"
        finally:
            await release_lock(lock_key, lock_value)
    # 没抢到锁：说明别人正在查数据库，稍等一下再看缓存
    await asyncio.sleep(0.05)
''', "python", "code/04-tools/redis/python/app/main.py", size=15, type_speed=80), at=0.0)
s.focus(code, [4, 5], at="SET")

s.say("抢到锁后再确认一次缓存，然后查库、写缓存、释放锁；没抢到就睡五十毫秒。演示脚本里，数据库从被查一百次变成一次。")
s.focus(code, [7, 8, 9, 10, 11, 12, 13, 14, 15], at="抢到锁后")
s.focus(code, [16, 17], at="没抢到")
s.hide(storm, at="演示脚本")
s.hide(c100, at="演示脚本")
s.add(Emoji(270, 330, "🔒", 56), at="演示脚本")
s.add(Flow(crowd, GREEN, once=True, speed=0.6), at="演示脚本")
s.add(Counter(270, 575, 100, 1, "数据库被查 {:.0f} 次", size=30, color=GREEN, duration=2.5), at="变成一次")


# ---------------------------------------------------------------------------
# 9. 雪崩
# ---------------------------------------------------------------------------
s = v.scene("缓存雪崩", "一大批 key 同时失效")
s.say("第三是雪崩：一大批 key 过期时间一样，同一时刻一起失效，请求全部涌向数据库。")
s.add(Text(60, 160, "大家都设 600 秒", 21, MUTED, align="left"), at="过期时间一样")
for i in range(6):
    s.add(Emoji(85, 200 + i * 30, "🔑", 22), at=0.15 + i * 0.03)
    s.add(Rect(110, 191 + i * 30, 420, 18, RED, radius=6, grow="right", alpha=0.75), at=0.15 + i * 0.03)
s.add(Line(530, 180, 530, 370, RED, 3, dashed=True), at="同一时刻")
s.add(Text(530, 390, "同一时刻全部过期", 20, RED, bold=True), at="同一时刻")
s.add(Card(1045, 190, 380, 70, "雪崩 = 大量 key 同时过期", icon="🏔️", color=RED, size=21), at="雪崩")
ava = s.add(Arrow((560, 275), (760, 275), RED, width=4), at="涌向")
s.add(Flow(ava, RED, count=8, speed=1.3), at="涌向")
s.add(Emoji(800, 275, "🗄️", 64, float_amp=2), at="涌向")
s.add(Emoji(765, 215, "💥", 36), at="数据库")

s.say("解法是过期时间加随机数，比如六百秒再加零到一百二十秒，让它们错开。")
s.add(Text(60, 440, "600 秒 + 随机 0 到 120 秒", 21, GREEN, align="left"), at="随机数")
for i, extra in enumerate([20, 95, 5, 120, 55, 80]):
    s.add(Rect(110, 465 + i * 25, 420 * (600 + extra) / 720, 16, GREEN, radius=6, grow="right", alpha=0.75),
          at=0.35 + i * 0.05)
s.add(Text(700, 530, "过期时间错开，压力被摊平", 21, GREEN), at="错开")

s.say("redis 整个挂了，就靠主从哨兵或集群，再加本地缓存和限流降级保护数据库。")
s.add(Text(1045, 290, "Redis 整个挂了怎么办", 22, AMBER, bold=True), at="整个挂了")
for i, (t, ic, w) in enumerate([("主从 + 哨兵 / 集群", "🛡️", "主从"), ("本地缓存先顶一阵", "💾", "本地缓存"),
                                ("限流、降级，保护数据库", "🚧", "限流")]):
    s.add(Card(1045, 360 + i * 82, 380, 66, t, icon=ic, color=AMBER, size=20), at=w)

# ---------------------------------------------------------------------------
# 10. Java：几道防线都在代码里
# ---------------------------------------------------------------------------
s = v.scene("代码：缓存的几道防线", "ProductCacheService.java")
s.say("这些防线写成 java 只有十几行。updateProduct 先改数据库，再删缓存。")
jc = s.add(Code(40, 128, 780, 480, '''
/** 更新数据：先改数据库，再删缓存（而不是更新缓存） */
public boolean updateProduct(long id, String name, double price) {
    boolean ok = db.updateProduct(id, name, price);
    if (ok) redis.delete(productKey(id));
    return ok;
}

private void saveToCache(String key, Optional<Product> product) {
    if (product.isEmpty()) {
        redis.opsForValue().set(key, NULL_MARKER,
                Duration.ofSeconds(NULL_TTL_SECONDS));          // 防穿透
        return;
    }
    long ttl = CACHE_TTL_SECONDS
            + ThreadLocalRandom.current().nextLong(CACHE_TTL_JITTER + 1); // 防雪崩
    redis.opsForValue().set(key, json.writeValueAsString(product.get()),
            Duration.ofSeconds(ttl));
}
''', "java", "code/04-tools/redis/java/.../ProductCacheService.java", size=16, type_speed=90), at=0.0)
s.focus(jc, [2, 3, 4, 5, 6], at="updateProduct")
s.add(Card(1035, 200, 390, 76, "先改库，再删缓存", icon="✍️", color=GREEN, size=22), at="先改数据库")

s.say("saveToCache 里，查不到就存空值标记防穿透，过期时间加随机数防雪崩，再加互斥锁防击穿，防线就齐了。")
s.focus(jc, [9, 10, 11, 12, 13], at="空值标记")
s.focus(jc, [14, 15, 16, 17], at="随机数")
s.add(Card(1035, 300, 390, 76, "空值缓存 → 防穿透", icon="📭", color=TEAL, size=22), at="防穿透")
s.add(Card(1035, 400, 390, 76, "随机过期 → 防雪崩", icon="🎲", color=AMBER, size=22), at="防雪崩")
s.add(Card(1035, 500, 390, 76, "互斥锁 → 防击穿", icon="🔒", color=PURPLE, size=22), at="防击穿")

# ---------------------------------------------------------------------------
# 11. 淘汰与持久化
# ---------------------------------------------------------------------------
s = v.scene("淘汰与持久化", "备菜台满了、断电了怎么办")
s.say("备菜台满了怎么办？由淘汰策略决定删谁。默认策略满了直接报错，纯缓存首选 LRU，删最久没用的。")
s.table(50, 135, [230, 370], ["淘汰策略", "意思"],
        [["noeviction", "默认：不删，写入直接报错"], ["allkeys-lru", "删最久没被用过的（缓存首选）"],
         ["allkeys-lfu", "删被用得最少的"], ["volatile-lru", "只在有过期时间的 key 里删"]],
        ats=["默认策略", "首选", 0.85, 0.9], row_h=50, size=19)
s.add(Pulse((350, 265, 300, 24), color=GREEN, duration=4), at="首选")
s.add(Card(350, 435, 600, 64, "缓存 key 一律设过期时间", icon="⏰", color=GREEN, size=21), at="删最久")

s.say("断电了呢？RDB 定期拍快照，恢复快但可能丢几分钟；AOF 把每个写操作记下来，每秒刷盘，最多丢一秒。")
s.add(Card(950, 190, 540, 110, "RDB 快照", sub="定期给备菜台拍照：恢复快，可能丢几分钟", icon="📸", color=BLUE, size=24,
           sub_size=18), at="RDB")
s.add(Card(950, 330, 540, 110, "AOF 追加日志", sub="每个写操作记小本子：每秒刷盘，最多丢 1 秒", icon="📒", color=PURPLE,
           size=24, sub_size=18), at="AOF")

s.say("但 redis 不是保证不丢数据的数据库，订单、支付必须以 mysql 为准。")
s.add(Card(950, 480, 540, 110, "重要数据以数据库为准", sub="纯缓存可以只开 RDB，甚至都不开", icon="⚠️", color=AMBER, size=24,
           sub_size=18), at="不是保证")

# ---------------------------------------------------------------------------
# 12. 部署架构
# ---------------------------------------------------------------------------
s = v.scene("部署架构", "单机、主从哨兵、集群")
s.say("部署方式有三种。单机最简单，适合开发测试，但挂了就没了。")
s.add(Panel(230, 330, 360, 400, "单机", BLUE), at="单机")
s.add(Node(230, 270, "Redis", "⚡", BLUE, w=160, h=120), at="单机最简单")
s.add(Text(230, 380, "开发测试、小项目", 20, MUTED), at="开发测试")
s.add(Card(230, 470, 300, 64, "挂了就没了", icon="💀", color=RED, size=21), at="挂了")

s.say("最常见的是主从加哨兵：主节点写，从节点复制数据；主节点一挂，哨兵投票让从节点顶上，像领班让副厨接替主厨。")
s.add(Panel(640, 330, 400, 400, "主从 + 哨兵（最常见）", GREEN), at="主从加哨兵")
master = s.add(Card(640, 220, 150, 70, "主", icon="👨‍🍳", color=GREEN, size=24), at="主节点写")
r1 = s.add(Card(560, 375, 130, 64, "从 1", icon="🧑‍🍳", color=TEAL, size=21), at="从节点")
r2 = s.add(Card(720, 375, 130, 64, "从 2", icon="🧑‍🍳", color=TEAL, size=21), at="从节点")
for rr in (r1, r2):
    ar = s.add(Arrow(master, rr, TEAL, width=2.5), at="复制数据")
    s.add(Flow(ar, TEAL, count=2, speed=0.8, size=5), at="复制数据")
s.add(Emoji(490, 220, "👀", 40, float_amp=2), at="哨兵")
s.add(Emoji(790, 220, "👀", 40, float_amp=2), at="哨兵")
s.add(Mark(640, 220, False, 50), at="一挂")
s.add(Pulse(r1, color=GREEN, duration=3), at="顶上")
s.add(Text(640, 470, "哨兵投票，从节点升为主", 20, GREEN), at="投票")

s.say("数据一台装不下，就上集群，切成一万六千多个槽分给多个主节点，代价是运维更复杂。")
s.add(Panel(1050, 330, 360, 400, "集群", PURPLE), at="集群")
for i, rng in enumerate(["0~5460", "5461~10922", "10923~16383"]):
    s.add(Card(1050, 205 + i * 85, 300, 66, f"主{i + 1} + 从{i + 1}", sub=f"槽 {rng}", icon="🧺", color=PURPLE, size=20,
               sub_size=16), at="分给")
s.add(Text(1050, 470, "16384 个槽，按 key 分区", 20, MUTED), at="槽")
s.add(Card(640, 585, 960, 56, "怎么选：单机 → 主从 + 哨兵 → 集群；不想运维就用云托管", icon="🧭", color=AMBER, size=21),
      at="代价")

# ---------------------------------------------------------------------------
# 13. 秒杀（Lua）
# ---------------------------------------------------------------------------
s = v.scene("秒杀扣库存", "Lua 脚本，绝不超卖")
s.say("再看秒杀：一百件商品几万人抢。先查库存再扣一，两个人同时看到还剩一件，就会超卖。")
rds = s.add(Node(440, 330, "Redis + Lua", "⚡", RED, w=190, h=130), at="秒杀")
for i in range(5):
    u = s.add(Emoji(100, 190 + i * 70, ["🙋", "🙋‍♂️", "🧑", "🙋‍♀️", "👩"][i], 46), at="几万人")
    ar = s.add(Arrow(u, rds, MUTED, width=2), at="几万人")
    s.add(Flow(ar, AMBER, count=2, speed=0.7 + i * 0.1, size=5), at="抢")
s.add(Bubble(440, 180, "两人同时看到还剩 1 件 → 超卖", w=360, color=RED, size=19, tail="down", icon="😱"), at="超卖")

s.say("解法是 Lua 脚本：检查是否买过、检查库存、扣库存、记录买家，写在一个脚本里，执行时不会被插队。")
lua = s.add(Code(650, 128, 590, 330, '''
-- KEYS[1] 库存，KEYS[2] 买家集合，ARGV[1] 用户 id
if redis.call('SISMEMBER', KEYS[2], ARGV[1]) == 1 then
    return -1   -- 已经买过了（一人限购一件）
end
local stock = tonumber(redis.call('GET', KEYS[1]) or '0')
if stock <= 0 then
    return 0    -- 卖完了
end
redis.call('DECR', KEYS[1])
redis.call('SADD', KEYS[2], ARGV[1])
return 1        -- 抢购成功
''', "lua", "SECKILL_LUA（Java、Python 共用）", size=17, type_speed=70), at="Lua 脚本")
s.focus(lua, [2, 3, 4], at="是否买过")
s.focus(lua, [5, 6, 7, 8], at="检查库存")
s.focus(lua, [9, 10], at="扣库存")

s.say("演示里五十个请求抢十件，恰好十个成功。真实系统还会把订单发到消息队列，后台慢慢写库。")
s.add(Text(440, 440, "库存", 20, MUTED), at="五十个")
s.add(Counter(440, 485, 10, 0, "{:.0f} 件", size=40, color=AMBER, duration=3), at="五十个")
s.add(Card(945, 525, 590, 70, "50 人抢 10 件：恰好 10 个成功，库存停在 0", icon="🎯", color=GREEN, size=21), at="恰好")
s.add(Card(440, 575, 330, 56, "订单 → 消息队列", icon="📨", color=PURPLE, size=20), at="消息队列")

# ---------------------------------------------------------------------------
# 14. 分布式锁 + 限流
# ---------------------------------------------------------------------------
s = v.scene("分布式锁与限流", "防重复支付、防刷接口")
s.say("分布式锁：连点三次支付，请求落到三台服务器，程序里的锁管不住。大家去 redis 抢同一把钥匙，NX 保证只有一个人拿到，PX 让锁自动过期。")
s.add(Panel(330, 345, 570, 440, "分布式锁：防重复支付", BLUE), at="分布式锁")
key = s.add(Node(470, 290, "lock:order:1", "🔑", AMBER, w=190, h=120, size=19), at="同一把钥匙")
for i, (n, ok) in enumerate([("服务器 A", True), ("服务器 B", False), ("服务器 C", False)]):
    srv = s.add(Card(150, 200 + i * 90, 160, 60, n, icon="🖥️", color=BLUE, size=19), at="三台服务器")
    ar = s.add(Arrow(srv, key, GREEN if ok else RED, width=2.5, dashed=not ok), at="抢同一把")
    s.add(Mark(265, 200 + i * 90, ok, 28), at="只有一个人")
s.add(Text(330, 450, "SET key 唯一值 NX PX 10000", 19, FG, mono=True), at="NX")

s.say("释放时先比较值再删除，写进 Lua 脚本；java 推荐直接用 Redisson，会自动续期。")
s.add(Text(330, 500, "释放：Lua 比较值再删除，不误删别人的锁", 19, MUTED), at="释放时")
s.add(Text(330, 540, "Java 推荐 Redisson（看门狗自动续期）", 19, GREEN), at="Redisson")

s.say("限流：每个 IP 十秒最多五次，用 INCR 给窗口计数，超了就拒绝。要更精确就用滑动窗口或令牌桶，或在网关层用 nginx。")
s.add(Panel(950, 345, 570, 440, "限流：每个 IP 10 秒最多 5 次", PURPLE), at="限流")
for i in range(7):
    ok = i < 5
    s.add(Card(740 + i * 70, 220, 58, 58, str(i + 1), color=GREEN if ok else RED, size=22), at=0.25 + i * 0.05)
    if not ok:
        s.add(Mark(740 + i * 70, 290, False, 30), at="拒绝")
s.add(Text(950, 350, "INCR rate:ip:窗口号 + EXPIRE 10", 19, FG, mono=True), at="INCR")
s.add(Card(950, 440, 500, 64, "更精确：滑动窗口 / 令牌桶", icon="🪣", color=PURPLE, size=21), at="滑动窗口")
s.add(Text(950, 520, "网关层：Spring Cloud Gateway / Nginx", 19, MUTED), at="网关层")

# ---------------------------------------------------------------------------
# 15. 和同类工具对比
# ---------------------------------------------------------------------------
s = v.scene("和同类工具怎么选", "Memcached、本地缓存、消息队列")
s.say("memcached 只有简单键值、不能持久化，新项目直接选 redis。本地缓存最快，但每台服务器各存一份，适合小而不变的数据。")
s.table(60, 135, [190, 250, 230, 230, 260], ["", "Redis", "Memcached", "本地缓存", "Kafka / RabbitMQ"],
        [["数据结构", "丰富", "只有键值", "看语言", "消息"], ["多台共享", "✅", "✅", "❌", "✅"],
         ["持久化", "RDB / AOF", "❌", "❌", "存硬盘"], ["速度", "亚毫秒", "亚毫秒", "纳秒到微秒", "毫秒级"],
         ["适合", "几乎所有缓存场景", "老系统简单缓存", "小而不变的数据", "消息不能丢、量大"]],
        ats=["memcached", "简单键值", "持久化", "最快", "适合"], row_h=58, size=20, highlight_col=1)

s.say("redis 也能当消息队列，小项目先用 Stream；消息不能丢、量大要回放，就交给 kafka 或 rabbitmq。")
s.add(Card(330, 560, 520, 70, "小量异步任务：Redis Stream 先顶上", icon="📨", color=TEAL, size=21), at="Stream")
s.add(Card(950, 560, 520, 70, "消息不能丢、要回放：Kafka / RabbitMQ", icon="📬", color=PURPLE, size=21), at="不能丢")

# ---------------------------------------------------------------------------
# 16. 常见的坑
# ---------------------------------------------------------------------------
s = v.scene("常见的坑", "踩过一次就记住了")
s.say("常见的坑：生产别用 KEYS 星号，会卡住 redis；大 key 要拆小；热 key 用本地缓存分担。")
pits = [("生产用 KEYS *", "卡住 Redis → 用 SCAN", "🧨", 250, 210, "KEYS"),
        ("大 key", "拆小；删除用 UNLINK", "🐘", 640, 210, "大 key"),
        ("热 key", "本地缓存 + 复制多份", "🔥", 1030, 210, "热 key"),
        ("不设过期时间", "内存一直涨 → 一律设过期", "⏰", 250, 360, "过期"),
        ("当成唯一存储", "会丢数据 → 以数据库为准", "💾", 640, 360, "唯一存储"),
        ("key 名乱起", "统一：业务:对象:id", "🏷️", 1030, 360, "命名")]
for t, sub, ic, x, y, w in pits[:3]:
    s.add(Card(x, y, 370, 110, t, sub=sub, icon=ic, color=RED, size=24, sub_size=18), at=w)
s.say("缓存一律设过期；别把 redis 当唯一存储；key 按业务、对象、id 统一命名。")
for t, sub, ic, x, y, w in pits[3:]:
    s.add(Card(x, y, 370, 110, t, sub=sub, icon=ic, color=RED, size=24, sub_size=18), at=w)
s.add(Text(640, 500, "例：shop:product:1001", 24, AMBER, mono=True), at="命名")

# ---------------------------------------------------------------------------
# 17. 总结
# ---------------------------------------------------------------------------
s = v.scene("总结", "Redis 选型检查清单")
s.say("总结：先排除 SQL 问题；读多写少、能接受短暂不一致再引入；读走 Cache Aside，写先改库再删缓存；三大问题各有解法；生产至少主从加哨兵。")
s.bullets(60, 170, [("✅", "先确认慢的原因不是 SQL、索引"), ("✅", "读多写少、能接受短暂不一致"), ("✅", "读：Cache-Aside；写：先改库再删缓存"),
                    ("✅", "过期加随机、空值缓存、互斥锁"), ("✅", "生产至少主从 + 哨兵")],
          ats=["排除 SQL", "读多写少", "读走", "三大问题", "主从加哨兵"], size=22, gap=66, max_w=560)

s.say("记住备菜台：它让厨房变快，但食材永远以仓库为准。下一节讲 kafka。")
s.add(Emoji(870, 250, "🧄", 80, float_amp=3), at="备菜台")
s.add(Emoji(1110, 250, "🏚️", 80, float_amp=3), at="仓库")
s.add(Arrow((920, 250), (1060, 250), MUTED, label="以仓库为准", both=True), at="仓库")
s.add(Card(990, 420, 460, 120, "Redis 让系统变快\n数据以数据库为准", icon="🎯", color=AMBER, size=26), at="变快")
s.add(Text(990, 530, "下一节：4.2 Kafka", 21, MUTED), at="下一节")

if __name__ == "__main__":
    v.main("../ch04-01-redis.mp4")
