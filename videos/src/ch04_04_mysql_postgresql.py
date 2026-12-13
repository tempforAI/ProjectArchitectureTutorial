"""
第 4 章第 4 节视频：MySQL 与 PostgreSQL（约 4 分钟）

预览：python ch04_04_mysql_postgresql.py --preview /tmp/rdbms_p.png
生成：python ch04_04_mysql_postgresql.py ../ch04-04-mysql-postgresql.mp4
"""
from __future__ import annotations

from explainer import (AMBER, BLUE, GREEN, MUTED, ORANGE, PURPLE, RED, TEAL, Arrow, Bars, Bubble, Card, Code,
                       Counter, Emoji, Flow, Mark, Node, Panel, Pulse, Text, Video)

v = Video("第 4 章 · 常用工具", "4.4 MySQL 与 PostgreSQL", accent=BLUE, accent2=TEAL)

# ---------------------------------------------------------------- 片头
v.cover("MySQL 与 PostgreSQL", "关系型数据库的选择",
        "订单、库存、支付，错一分钱都不行的数据，最后都落在关系型数据库里。这一节讲怎么用对它，怎么选，以及扛不住了怎么办。",
        ["🗄️", "🐬", "🐘", "📒"])

# ---------------------------------------------------------------- 1. 比喻
s = v.scene("先打个比方", "饭馆的总账房")
s.say("关系型数据库就像饭馆的总账房。账本是一张张表格，有目录可以快速翻到要找的那页，记账要么全记要么全不记，很多伙计同时记账也不会乱。")
s.add(Node(200, 300, "总账房", "📒", BLUE, w=190, h=160), at="总账房")
feats = [("表格", "订单表 · 库存表", "📋", 190), ("目录", "索引", "🔖", 290), ("全记或全不记", "事务", "🔒", 390),
         ("多人记账不乱", "并发控制", "👥", 490)]
for title, sub, ic, y in feats:
    s.add(Card(560, y, 330, 80, title, sub, ic, TEAL, size=22),
          at={"表格": "表格", "目录": "目录", "全记或全不记": "全不记", "多人记账不乱": "不会乱"}[title])
s.add(Emoji(200, 470, "✍️", 52, float_amp=5), at="账本")
s.say("MySQL像连锁快餐店的账房，标准、好招人；PostgreSQL像大酒楼的账房，什么菜都能做。")
s.add(Card(1050, 260, 330, 120, "MySQL", "标准化 · 生态最成熟", "🐬", BLUE, size=26), at="MySQL")
s.add(Card(1050, 420, 330, 120, "PostgreSQL", "功能最全 · 扩展丰富", "🐘", PURPLE, size=24), at="PostgreSQL")

# ---------------------------------------------------------------- 2. 索引
s = v.scene("索引：账本的目录", "同一条查询，快一百倍")
s.say("看「我的订单」页面这条查询：查四十二号用户已付款的最近十个订单。三十万行的表，没有索引，数据库只能一行行翻，九十毫秒。")
s.add(Card(640, 170, 980, 70, "WHERE user_id = 42 AND status = 'PAID' ORDER BY created_at DESC LIMIT 10",
           "", "🔎", MUTED, size=20), at="这条查询")
s.add(Panel(330, 415, 500, 330, "没有索引：全表扫描", RED), at="没有索引")
for i in range(5):
    s.add(Card(330, 300 + i * 42, 420, 30, "", "", "", RED, size=14), at="一行行翻")
s.add(Pulse((330, 405, 220, 130), color=RED), at="一行行翻")
s.add(Counter(330, 540, 0, 90.8, "{:.1f} 毫秒", size=40, color=RED, duration=1.5), at="九十毫秒")
s.say("建一个联合索引，列的顺序是先等值、再排序：用户、状态、下单时间。数据库在目录里直接找到那一段，倒着取十条，连排序都省了，不到一毫秒。")
s.add(Panel(950, 415, 500, 330, "联合索引：(user_id, status, created_at)", GREEN), at="联合索引")
s.add(Card(950, 330, 420, 60, "user_id → status → created_at", "", "🔖", GREEN, size=20), at="先等值")
s.add(Card(950, 420, 420, 60, "(42, PAID) 这一段倒着取 10 条", "", "⚡", GREEN, size=20), at="倒着取十条")
s.add(Counter(950, 540, 90.8, 0.58, "{:.2f} 毫秒", size=40, color=GREEN, duration=1.5), at="不到一毫秒")

# ---------------------------------------------------------------- 3. 隔离级别
s = v.scene("隔离级别", "MySQL 和 PostgreSQL 不一样的地方")
s.say("事务A先读库存，读到一百；这时事务B把库存减了十并提交。在可重复读级别下，A再读，看到的还是一百，这叫快照。")
ta = s.add(Card(250, 200, 300, 80, "事务 A", "可重复读", "🅰️", BLUE, size=24), at="事务A")
tb = s.add(Card(250, 470, 300, 80, "事务 B", "自动提交", "🅱️", ORANGE, size=24), at="事务B")
s.add(Bubble(560, 200, "读库存：100", w=200, color=BLUE, tail="left"), at="读到一百")
s.add(Bubble(560, 470, "stock - 10，提交", w=220, color=ORANGE, tail="left"), at="减了十")
s.add(Bubble(800, 200, "再读：还是 100", w=220, color=TEAL, tail="left"), at="还是一百")
s.say("接着A执行库存减一。MySQL不报错，基于最新的九十减一，得到八十九；PostgreSQL直接报错，要求整个事务重试。")
s.add(Card(560, 340, 340, 90, "MySQL：成功，变成 89", "UPDATE 读最新值", "🐬", BLUE, size=22), at="MySQL不报错")
s.add(Card(950, 340, 360, 90, "PostgreSQL：报错 40001", "要求重试整个事务", "🐘", PURPLE, size=22), at="直接报错")
s.add(Mark(1160, 300, ok=False, size=40), at="要求整个事务重试")
s.add(Text(860, 560, "别指望隔离级别帮你扣库存", 24, AMBER, bold=True), at="整个事务重试")

# ---------------------------------------------------------------- 4. 朴素写法超卖
s = v.scene("200 人抢 100 件", "先查再写，为什么会超卖")
s.say("秒杀：库存一百件，两百个人同时抢。最朴素的写法是先查库存，在程序里减一，再把新值写回去。")
u1 = s.add(Node(170, 250, "买家甲", "🙋", BLUE, w=150, h=120), at="两百个人")
u2 = s.add(Node(170, 470, "买家乙", "🙋‍♂️", TEAL, w=150, h=120), at="两百个人")
dbn = s.add(Node(620, 360, "库存表", "🗄️", PURPLE, w=170, h=140), at="先查库存")
a1 = s.add(Arrow(u1, dbn, color=BLUE, label="读到 50"), at="先查库存")
a2 = s.add(Arrow(u2, dbn, color=TEAL, label="读到 50"), at="先查库存")
s.add(Flow(a1, color=BLUE, count=1, speed=0.5), at="再把新值")
s.add(Flow(a2, color=TEAL, count=1, speed=0.5), at="再把新值")
s.say("两个人同时读到五十，都写回四十九，卖了两件只扣了一件。实测结果：卖出两百件，库存只少了十二件。")
s.add(Bubble(620, 540, "都写回 49", w=200, color=RED, tail="up"), at="都写回")
s.add(Text(1040, 250, "卖出", 26, MUTED), at="卖出两百件")
s.add(Counter(1040, 310, 0, 200, "{:.0f} 件", size=52, color=RED, duration=1.5), at="卖出两百件")
s.add(Text(1040, 410, "库存只少了", 26, MUTED), at="只少了十二件")
s.add(Counter(1040, 470, 0, 12, "{:.0f} 件", size=52, color=RED, duration=1.5), at="只少了十二件")

# ---------------------------------------------------------------- 5. Java 乐观锁 / 悲观锁
s = v.scene("悲观锁和乐观锁", "Java 版")
JAVA = '''// 悲观锁：读的时候就锁住这一行，别人排队
int stock = (int) Jdbc.scalar(conn,
        "SELECT stock FROM product WHERE id = 1 FOR UPDATE");

// 乐观锁：不加锁，更新时检查版本号
List<Object> row = Jdbc.query(conn,
        "SELECT stock, version FROM product WHERE id = 1").get(0);
int n = Jdbc.update(conn, "UPDATE product SET stock = stock - 1, "
        + "version = version + 1 WHERE id = 1 AND version = ?", version);
if (n == 1) return new Outcome("sold", retries);   // 成功
retries++;                                          // 被抢先了，重来'''
s.say("第一种是悲观锁，查询时加上FOR UPDATE，把这一行锁住，别人只能排队等我提交。")
code = s.add(Code(40, 125, 860, 350, JAVA, "java", "StockService.java", size=16, type_speed=110), at=0.0)
s.focus(code, [2, 3], at="悲观锁")
s.add(Card(1080, 220, 320, 100, "悲观锁", "正确 · 大家排队", "🔒", BLUE, size=24), at="锁住")
s.say("第二种是乐观锁，不加锁，更新时带上读到的版本号。影响一行就是成功，零行说明被别人抢先了，重新来。")
s.focus(code, [8, 9, 10, 11], at="版本号")
s.add(Card(1080, 380, 320, 100, "乐观锁", "正确 · 冲突多就狂重试", "🔁", ORANGE, size=22), at="乐观锁")
s.add(Pulse(code, color=ORANGE), at="重新来")

# ---------------------------------------------------------------- 6. Python 条件更新 + 结果
s = v.scene("最简单的正确写法", "条件更新 · Python 版")
PY = '''def buy_atomic(conn):
    """判断和扣减在一条 SQL 里，数据库保证原子执行"""
    _, n = run(conn, "UPDATE product SET stock = stock - 1 "
                     "WHERE id = 1 AND stock > 0")
    return "sold" if n == 1 else "sold_out"'''
s.say("第三种最简单：把判断库存大于零和扣减写进同一条SQL，影响一行就是买到了，零行就是卖完了。")
code = s.add(Code(40, 125, 760, 200, PY, "python", "main.py", size=17, type_speed=110), at=0.0)
s.focus(code, [3, 4], at="同一条SQL")
s.say("看实测耗时：条件更新最快，悲观锁要排队，乐观锁重试了一千多次最慢。扣库存、扣余额，首选条件更新。")
s.add(Bars(140, 400, [("条件更新", 207, GREEN), ("悲观锁", 1005, BLUE), ("乐观锁", 1256, ORANGE)], length=620,
           bar_h=40, gap=66, size=22, unit=" 毫秒", label_w=190), at="实测耗时")
s.add(Bubble(1080, 250, "乐观锁：重试 1483 次", w=300, color=ORANGE, icon="🔁"), at="重试了一千多次")
s.add(Mark(1080, 440, ok=True, size=56), at="首选条件更新")

# ---------------------------------------------------------------- 7. JSON
s = v.scene("JSON 怎么存", "MySQL 的 JSON 列 vs PostgreSQL 的 JSONB")
s.say("手机有品牌和标签，衣服有尺码和颜色，商品属性很适合存成JSON。要查华为加五G的手机，MySQL需要生成列和多值索引，每个字段单独想办法。")
s.add(Card(640, 175, 700, 60, '{"brand": "华为", "storage": 256, "tags": ["5G", "NFC"]}', "", "📱", MUTED,
           size=20), at="存成JSON")
s.add(Panel(345, 415, 530, 330, "MySQL：JSON 列", BLUE), at="MySQL需要")
s.add(Card(345, 330, 450, 70, "生成列 brand + 普通索引", "", "🧩", BLUE, size=20), at="生成列")
s.add(Card(345, 420, 450, 70, "多值索引 + MEMBER OF", "", "🧩", BLUE, size=20), at="多值索引")
s.add(Counter(345, 530, 27.1, 16.7, "{:.1f} 毫秒", size=34, color=BLUE, duration=1.5), at="单独想办法")
s.say("PostgreSQL的JSONB加一个GIN索引，所有键和值都进了索引，新加属性也不用改。")
s.add(Panel(935, 415, 530, 330, "PostgreSQL：JSONB", PURPLE), at="JSONB")
s.add(Card(935, 330, 450, 70, "一个 GIN 索引", "", "🔖", PURPLE, size=20), at="GIN索引")
s.add(Card(935, 420, 450, 70, "attrs @> 包含查询", "", "🔍", PURPLE, size=20), at="所有键和值")
s.add(Counter(935, 530, 28.5, 2.5, "{:.1f} 毫秒", size=34, color=PURPLE, duration=1.5), at="新加属性")

# ---------------------------------------------------------------- 8. 扩展路线
s = v.scene("一个库扛不住了", "按顺序来，越往后越贵")
s.say("数据库扛不住了，按顺序来：先加索引、优化SQL，再加缓存。读太多，做读写分离；数据或写入超过单机，才分库分表，或者换TiDB这样的分布式数据库。")
steps = [("加索引 · 优化 SQL", "📈", GREEN, "加索引"), ("加缓存", "⚡", TEAL, "再加缓存"),
         ("读写分离", "📚", BLUE, "读写分离"), ("分库分表", "🧱", ORANGE, "分库分表"),
         ("分布式数据库", "🌐", PURPLE, "TiDB")]
prev = None
for i, (name, ic, col, key) in enumerate(steps):
    c = s.add(Card(150 + i * 245, 260, 210, 100, name, "", ic, col, layout="col", size=20), at=key)
    if prev is not None:
        s.add(Flow(s.add(Arrow(prev, c, color=MUTED), at=key), color=col, count=1, speed=0.5), at=key)
    prev = c
s.say("分库分表的代价很大：查询必须带分片键，跨库没法关联，扩容要搬数据。Java项目常用ShardingSphere，让分片对代码透明。")
s.add(Bubble(640, 470, "单表几千万行，加对索引毫无压力，别急着拆", w=560, color=AMBER, icon="⚠️", tail="up"),
      at="代价很大")
s.add(Text(640, 570, "ShardingSphere：业务照常写 SQL，配置决定去哪个库哪张表", 22, MUTED), at="ShardingSphere")

# ---------------------------------------------------------------- 9. 对比表
s = v.scene("三者对比", "MySQL · PostgreSQL · TiDB")
s.say("放在一起比。MySQL生态最成熟、好运维；PostgreSQL复杂查询和JSON最强，还有地理、向量这些扩展；TiDB加机器就能扩容，但小数据量是浪费。")
s.table(80, 140, [240, 300, 300, 280], ["", "MySQL", "PostgreSQL", "TiDB"],
        [["复杂查询", "一般", "最强", "一般"],
         ["JSON", "JSON + 生成列", "JSONB + GIN", "JSON"],
         ["扩展插件", "少", "PostGIS · pgvector", "少"],
         ["扩容", "分库分表", "分库分表", "加机器"],
         ["运维门槛", "低", "低到中", "中到高"]],
        ats=["MySQL生态", "复杂查询", "向量", "加机器", "小数据量"], row_h=62, size=21)

# ---------------------------------------------------------------- 10. 决策树
s = v.scene("怎么选", "")
s.say("怎么选？公司已经有成熟的体系，就跟着用；需要地理、向量、复杂JSON，选PostgreSQL；单机装不下，选分布式数据库；其他情况两个都行，选团队熟的。")
nodes = {
    "q1": (640, 160, "已有 MySQL / PG 体系？", "q"),
    "a1": (250, 275, "跟着用", "a"),
    "q2": (880, 275, "要 GIS · 向量 · 复杂 JSON？", "q"),
    "a2": (600, 395, "PostgreSQL", "a"),
    "q3": (1060, 395, "单机装不下？", "q"),
    "a3": (830, 520, "TiDB / 分库分表", "a"),
    "a4": (1130, 520, "选团队熟的", "a"),
}
edges = [("q1", "a1", "是"), ("q1", "q2", "否"), ("q2", "a2", "是"), ("q2", "q3", "否"), ("q3", "a3", "是"),
         ("q3", "a4", "否")]
s.tree(nodes, edges, ats=["成熟的体系", "跟着用", "需要地理", "选PostgreSQL", "单机装不下", "选分布式数据库", "选团队熟的"],
       w=290, h=58, size=19)

# ---------------------------------------------------------------- 11. 总结
s = v.scene("一句话总结", "")
s.say("记住四件事：写完SQL先看执行计划；扣减用条件更新，别先查再写；事务里不要调外部接口；单库没用到极致之前，别分库分表。代码在仓库里，一条命令就能跑。")
s.bullets(300, 230, [("🔎", "写完 SQL 先 EXPLAIN，联合索引先等值再排序"), ("➖", "扣减用条件更新，别先查再写"),
                     ("⏱️", "事务要短，里面不调外部接口"), ("🧱", "单库用到极致之前，别分库分表")],
          ats=["执行计划", "条件更新", "外部接口", "别分库分表"], size=24, gap=70, max_w=760)
s.add(Emoji(1080, 330, "🐘", 96, float_amp=6), at="执行计划")
s.add(Emoji(1080, 480, "🐬", 80, float_amp=6), at="条件更新")

if __name__ == "__main__":
    v.main("../ch04-04-mysql-postgresql.mp4")
