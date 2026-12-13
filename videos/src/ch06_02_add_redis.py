"""
第 6 章第 2 节视频：用户多了，加 Redis 缓存（约 4 分钟）

预览：python ch06_02_add_redis.py --preview /tmp/ch6_p.png
生成：python ch06_02_add_redis.py ../ch06-02-add-redis.mp4
"""
from __future__ import annotations

from explainer import (AMBER, BLUE, GREEN, MUTED, ORANGE, PINK, PURPLE, RED, TEAL, Arrow, Bars, Bubble, Card,
                       Code, Counter, Emoji, Flow, Mark, Node, Panel, Pulse, Text, Video)

v = Video("第 6 章 · 贯穿实战", "6.2 加 Redis 缓存", accent=BLUE, accent2=AMBER)

# ---------------------------------------------------------------- 片头
v.cover("用户多了：加 Redis 缓存", "电商下单系统的十年演进 · 第 2 步",
        "这一节来到第二年，生意好起来，数据库开始扛不住。看看信号是什么，为什么选 Redis，又带来了哪些新麻烦。",
        ["🧑‍🍳", "🥬", "📋", "🏆"])

# ---------------------------------------------------------------- 1. 信号
s = v.scene("第二年发生了什么", "监控大盘上的信号")
s.say("一次直播带货，降噪耳机卖爆了。三个月里，日活从五千涨到了三十万。好在第一天就接了监控，大家在大盘上看到了这些数字。")
s.add(Counter(260, 220, 5000, 300000, size=56, color=AMBER, fmt="{:,.0f}"), at="日活从五千")
s.add(Text(260, 290, "日活", 24, MUTED), at="日活从五千")
sig = [("📈", "商品详情 QPS", "10 → 1500", RED, "大盘上"),
       ("🐢", "商品详情 P99", "80 ms → 1200 ms", RED, "这些数字"),
       ("🔥", "数据库 CPU", "5% → 85%", RED, "这些数字")]
for i, (ic, name, val, col, at) in enumerate(sig):
    s.add(Card(820, 190 + i * 95, 560, 80, name, sub=val, icon=ic, color=col, size=24, layout="row"), at=0.55 + i * 0.12)
s.say("先查慢查询日志，SQL 都走了索引。慢是因为同一批数据被反复读：读写比一百比一，百分之五的商品占了八成访问。")
s.add(Bars(110, 470, [("读", 100, BLUE), ("写", 1, ORANGE)], length=360, label_w=80, unit="", bar_h=34,
           gap=56, size=22), at="读写比")
s.add(Bubble(900, 500, "5% 的商品占了 80% 的访问", w=440, icon="🎯", tail=None, color=AMBER), at="百分之五")
s.say("这正好命中上一节 ADR 写的信号：数据库 CPU 超过百分之七十。")
s.add(Pulse((820, 380, 280, 40), color=RED, duration=5), at="百分之七十")

# ---------------------------------------------------------------- 2. 比喻
s = v.scene("先打个比方", "请个帮手，加个备菜台")
s.say("面馆出名了，门口排起长队。你大部分时间不在煮面，而是一次次跑去冰柜拿同样的葱花。")
boss = s.add(Node(220, 230, "老板", "🧑‍🍳", AMBER, w=150, h=120), at="面馆出名")
fridge = s.add(Node(620, 230, "冰柜", "🧊", TEAL, w=150, h=120, sub="真账本"), at="冰柜")
run = s.add(Arrow(boss, fridge, both=True, color=RED, label="跑了几百趟"), at="一次次")
fl = s.add(Flow(run, icon="🥬", count=3, speed=0.7, size=9), at="一次次")
s.say("于是你做了三件事。灶台边加一个备菜台，常用的东西提前放手边。门口挂一块小黑板，写今天还剩几碗，卖完就擦掉。"
      "墙上再贴一张热销榜，卖一碗画一笔。")
s.hide(run, at=0.0)
s.hide(fl, at=0.0)
items = [("🥬", "备菜台", "商品信息缓存", BLUE, "备菜台"),
         ("📋", "小黑板", "库存预扣", ORANGE, "小黑板"),
         ("🏆", "热销榜", "销量排行", PURPLE, "热销榜")]
for i, (ic, name, sub, col, at) in enumerate(items):
    s.add(Card(200 + i * 340, 430, 300, 100, name, sub=sub, icon=ic, color=col, size=26), at=at)
s.say("注意，冰柜仍然是唯一的真账本，备菜台上的只是副本。")
s.add(Bubble(1040, 230, "副本可以丢，账本不能错", w=360, icon="📒", tail="left", color=GREEN), at="唯一的真账本")

# ---------------------------------------------------------------- 3. 选项
s = v.scene("有哪些选项", "不只是加 Redis")
s.say("数据库被读请求压垮了，能做的不只是加 Redis。加应用服务器没用，瓶颈在数据库。剩下四个选项用加权打分比一比。")
s.add(Card(240, 165, 400, 60, "加应用服务器：瓶颈不在这", icon="🖥️", color=RED, size=22, layout="row"), at="加应用服务器")
s.add(Mark(480, 165, ok=False, size=40), at="没用")
s.table(80, 220, [250, 180, 180, 160, 150, 170],
        ["方案", "解决程度", "一致性风险低", "运维低", "改造小", "加权总分"],
        [["数据库升配", "2", "5", "4", "5", "47"],
         ["读写分离", "3", "3", "3", "3", "39"],
         ["本地缓存", "2", "3", "5", "4", "42"],
         ["Redis", "5", "3", "3", "3", "49"]],
        ats=["四个选项", "比一比", 0.85, 0.95], row_h=58, size=23, header_color=BLUE, highlight_col=5)
s.say("Redis 胜在解决程度：预扣和排行榜都要多台机器共享一份。数据库升配也不浪费，用来先止血。")
s.add(Pulse((570, 482, 490, 29), color=GREEN, duration=6), at="Redis 胜在")
s.add(Mark(1110, 482, ok=True, size=46), at="Redis 胜在")
s.add(Pulse((570, 308, 490, 29), color=AMBER, duration=4), at="先止血")
s.add(Text(640, 580, "先止血，再治病", 30, AMBER, bold=True), at="先止血")

# ---------------------------------------------------------------- 4. 设计
s = v.scene("设计", "Redis 放在三个位置")
s.say("设计上，Redis 放在三个位置。第一，商品详情先查缓存，没命中才查数据库。")
app = s.add(Panel(300, 360, 420, 400, "单体应用 × N 台", AMBER), at="三个位置")
cat = s.add(Card(300, 230, 300, 70, "商品模块", icon="🛍️", color=BLUE, size=22), at="商品详情")
odr = s.add(Card(300, 360, 300, 70, "订单模块", icon="🧾", color=ORANGE, size=22), at=0.95)
pay = s.add(Card(300, 490, 300, 70, "支付模块", icon="💳", color=PURPLE, size=22), at=0.95)
rd = s.add(Node(760, 340, "Redis", "⚡", RED, w=170, h=130, sub="副本 · 门卫"), at="先查缓存")
db = s.add(Node(1110, 500, "MySQL", "🗄️", GREEN, w=170, h=130, sub="真账本"), at="才查数据库")
a1 = s.add(Arrow(cat, rd, label="① 先查", color=BLUE), at="先查缓存")
s.add(Flow(a1, count=3, speed=0.8, color=BLUE), at="先查缓存")
s.add(Arrow(rd, db, label="没命中", color=MUTED, dashed=True), at="没命中")
s.say("第二，下单先在 Redis 预扣库存，卖完了直接拒绝，请求根本不进数据库。第三，支付成功给热销榜加一分。")
a2 = s.add(Arrow(odr, rd, label="② 预扣", color=ORANGE), at="预扣库存")
s.add(Arrow(odr, db, label="够了才进事务", color=GREEN), at="不进数据库")
s.add(Arrow(pay, rd, label="③ 销量 +1", color=PURPLE, curve=-0.15), at="热销榜")
s.say("还有一点：缓存的是商品信息，不包括库存。库存变得太快，放一起命中率会很低。")
s.add(Card(980, 150, 440, 56, "product:info:1　名称、价格", icon="📄", color=BLUE, size=20, layout="row"),
      at="缓存的是商品信息")
s.add(Card(980, 215, 440, 56, "stock:1　库存单独一个 key", icon="🔢", color=ORANGE, size=20, layout="row"),
      at="不包括库存")
s.add(Bubble(1070, 330, "变化快慢不同，分开存", w=330, size=20, icon="✂️", tail=None), at="命中率")

# ---------------------------------------------------------------- 5. 缓存代码
s = v.scene("关键代码一", "Cache-Aside：先查缓存，没有再查库")
s.say("读的时候，先查 Redis，命中就直接返回。没命中再查数据库，查到了写回缓存，这叫 Cache-Aside。")
code = s.add(Code(60, 140, 760, 330, """public Lookup get(long id, boolean useCache) {
    String cached = redis.opsForValue().get(key(id));
    if (NULL_MARKER.equals(cached)) return new Lookup(null, "cache(null)");
    if (cached != null) return new Lookup(fromJson(cached), "cache");
    Product p = loadFromDb(id);                 // 没命中：查库
    if (p == null) {                            // 不存在：缓存空值 60 秒
        redis.opsForValue().set(key(id), NULL_MARKER, 60, SECONDS);
    } else {                                    // 过期时间加随机数
        long ttl = 600 + random.nextLong(121);
        redis.opsForValue().set(key(id), toJson(p), ttl, SECONDS);
    }
    return new Lookup(p, "db");
}""", "java", "ProductCacheService.java", size=16, type_speed=90), at="读的时候")
s.focus(code, [2, 4], at="先查 Redis")
s.focus(code, [5, 10], at="没命中")
s.say("两个细节。查不到的商品也缓存空值，免得被人反复打穿数据库。过期时间加随机数，免得同一秒过期。")
s.focus(code, [6, 7], at="空值")
s.focus(code, [9], at="随机数")
s.add(Card(1040, 230, 380, 80, "防穿透", sub="不存在的也缓存 60 秒", icon="🛡️", color=TEAL, size=24), at="打穿数据库")
s.add(Card(1040, 340, 380, 80, "防雪崩", sub="过期时间错开", icon="❄️", color=BLUE, size=24), at="同一秒过期")
s.say("改商品时，先改数据库，再删缓存。顺序反了，旧数据可能又被写回缓存。")
s.add(Card(640, 560, 820, 70, "改数据：先改数据库 → 再删缓存", icon="✏️", color=GREEN, size=24, layout="row"),
      at="先改数据库")

# ---------------------------------------------------------------- 6. 库存预扣
s = v.scene("关键代码二", "Redis 当门卫，数据库当账本")
s.say("库存预扣用一段 Lua 脚本，把检查够不够和扣减合成一步。Redis 执行脚本时不会插进别的命令，相当于原子操作。")
code = s.add(Code(60, 140, 640, 200, """local s = redis.call('GET', KEYS[1])
if not s then return -1 end
if tonumber(s) < tonumber(ARGV[1]) then return 0 end
redis.call('DECRBY', KEYS[1], ARGV[1])
return 1""", "lua", "redis_stock.py 里的 Lua", size=18, type_speed=60), at="Lua 脚本")
s.focus(code, [3, 4], at="合成一步")
s.say("预扣成功才进数据库事务。数据库那条带条件的 UPDATE 还留着，双保险。数据库失败了，就把 Redis 预扣的加回去，这叫补偿。")
flow = [("⚡", "Redis 预扣", ORANGE, "预扣成功"), ("🗄️", "数据库事务", GREEN, "带条件的"),
        ("↩️", "失败就补偿", RED, "补偿")]
for i, (ic, name, col, at) in enumerate(flow):
    s.add(Card(980, 170 + i * 100, 400, 76, name, icon=ic, color=col, size=24, layout="row"), at=at)
s.say("效果最明显的是抢购：三十个人抢十双限量球鞋，二十个注定失败的请求，在 Redis 那一步就被挡掉，连数据库的门都没进。")
s.add(Emoji(160, 480, "👟", 80, float_amp=4), at="三十个人")
s.add(Bars(300, 430, [("下单成功", 10, GREEN), ("被 Redis 挡掉", 20, ORANGE)], max_value=22, length=480,
           label_w=190, unit=" 个", bar_h=38, gap=62, size=22), at="十双")
s.add(Bubble(900, 590, "注定失败的请求不进数据库", w=380, icon="🚪", tail=None, color=ORANGE), at="门都没进")

# ---------------------------------------------------------------- 7. 压测
s = v.scene("压测：前后对比", "50 并发，10 秒")
s.say("用五十个并发压十秒商品详情。不走缓存时，两种语言都卡在三百二十 QPS 左右，这就是我们模拟的数据库上限。")
b1 = s.add(Bars(120, 200, [("Java 不走缓存", 319, MUTED), ("Python 不走缓存", 319, MUTED)], max_value=2600,
                length=700, label_w=230, unit=" QPS", bar_h=40, gap=62, size=22), at="不走缓存")
s.say("走缓存以后，Java 到了两千五，Python 到了一千六，平均响应从一百五十多毫秒降到二三十毫秒。"
      "而且这十秒里，数据库一次都没被查。")
s.add(Bars(120, 340, [("Java 走缓存", 2527, BLUE), ("Python 走缓存", 1596, AMBER)], max_value=2600, length=700,
           label_w=230, unit=" QPS", bar_h=40, gap=62, size=22), at="走缓存以后")
s.add(Counter(300, 560, 157, 20, size=46, color=GREEN, fmt="{:.0f} ms"), at="平均响应")
s.add(Text(300, 610, "平均响应", 20, MUTED), at="平均响应")
s.add(Counter(860, 560, 3200, 0, size=46, color=GREEN, fmt="{:.0f} 次"), at="一次都没被查")
s.add(Text(860, 610, "10 秒内数据库查询", 20, MUTED), at="一次都没被查")
s.say("别迷信绝对数字，重要的是数量级的变化，和瓶颈挪到了哪里。")
s.add(Bubble(1100, 470, "看数量级，看瓶颈移到哪", w=300, size=20, icon="🔍", tail=None, color=BLUE), at="数量级")

# ---------------------------------------------------------------- 8. 代价
s = v.scene("付出了什么代价", "数据从一份变成两份")
s.say("快了这么多，代价是什么？最根本的一条：数据从一份变成了两份。每个功能都得多想一层，缓存和数据库会不会不一致。")
s.add(Node(330, 250, "MySQL", "🗄️", GREEN, w=160, h=120, sub="真账本"), at="一份")
s.add(Node(650, 250, "Redis", "⚡", RED, w=160, h=120, sub="副本"), at="两份")
s.add(Text(490, 250, "≠ ?", 40, RED, bold=True), at="不一致")
costs = [("🔁", "库存补偿也会失败，要定时对账", ORANGE, "对账"),
         ("💸", "算钱必须查数据库，不能用缓存里的价格", RED, "算钱"),
         ("🛠️", "多一个组件要部署、监控、高可用", PURPLE, "多一个组件"),
         ("💥", "Redis 挂了，依赖它的功能一起挂", PINK, "Redis 挂了")]
s.say("补偿可能失败，要定时对账。算钱必须查数据库。多一个组件要运维，Redis 挂了，依赖它的功能一起挂。")
for i, (ic, txt, col, at) in enumerate(costs):
    s.add(Card(640, 390 + i * 58, 820, 50, txt, icon=ic, color=col, size=21, layout="row"), at=at)

# ---------------------------------------------------------------- 9. 早晚 + 下一步
s = v.scene("早了会怎样，晚了会怎样", "以及下一步的信号")
s.say("如果第一天就上 Redis，天天操心一致性，却换不来好处。如果拖到全站卡死才加，仓促上线，很容易写错顺序。")
s.add(Card(330, 210, 500, 120, "太早", sub="每天操心一致性，换不来好处", icon="🐣", color=AMBER, size=28), at="第一天就上")
s.add(Card(950, 210, 500, 120, "太晚", sub="全站卡死后仓促上线，顺序写错", icon="🚒", color=RED, size=28), at="拖到全站卡死")
s.say("下一步看什么信号？支付回调越来越慢，短信和物流拖着用户干等。主流程里夹了太多能晚点做的事，该上消息队列了。")
s.add(Bars(140, 420, [("回调里的短信", 300, AMBER), ("回调里的物流", 500, RED)], max_value=520, length=380,
           label_w=200, unit=" ms", bar_h=40, gap=62, size=22), at="支付回调")
s.add(Card(1050, 460, 400, 110, "下一步：上消息队列", sub="主流程只做必要的事", icon="🎫", color=BLUE, size=26),
      at="该上消息队列")

# ---------------------------------------------------------------- 10. 工具 + 总结
s = v.scene("工具点名与总结")
s.say("点名的工具：Redis 用主从加哨兵或云托管，Java 用 Spring Data Redis，Python 用 redis 客户端。"
      "监控用 Prometheus 盯命中率，压测用 JMeter 或 k6。决定写进 ADR 零零二。")
tools = [("⚡", "Redis", "主从 + 哨兵 / 云托管", RED, "Redis"),
         ("🌱", "Spring Data Redis", "Java 客户端", GREEN, "Spring Data Redis"),
         ("🐍", "redis-py", "Python 客户端", BLUE, "Python 用"),
         ("📈", "Prometheus + Grafana", "盯命中率和内存", AMBER, "监控用"),
         ("🏋️", "JMeter / k6", "专业压测", PURPLE, "压测用"),
         ("📝", "ADR-002", "写下代价和重评信号", TEAL, "ADR")]
for i, (ic, name, sub, col, at) in enumerate(tools):
    x = 240 + (i % 3) * 400
    y = 180 + (i // 3) * 115
    s.add(Card(x, y, 360, 92, name, sub=sub, icon=ic, color=col, size=22), at=at)
s.say("一句话总结：读多、热点集中、数据库被同一批数据压垮时，才加 Redis。缓存是副本，数据库才是账本。"
      "下一节，外卖单多了，面馆要装一套叫号系统，也就是 Kafka。")
s.add(Text(640, 450, "缓存是副本，数据库才是账本", 38, BLUE, bold=True), at="缓存是副本")
s.add(Card(640, 560, 560, 90, "下一节：6.3 加 Kafka 做异步", sub="外卖单多了，装个叫号系统", icon="🎫", color=AMBER,
           size=26), at="下一节")

if __name__ == "__main__":
    v.main("../ch06-02-add-redis.mp4")
