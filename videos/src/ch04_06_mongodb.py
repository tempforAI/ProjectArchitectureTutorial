"""
第 4 章第 6 节视频：MongoDB（约 4 分钟）

预览：python ch04_06_mongodb.py --preview /tmp/mongo_p.png
生成：python ch04_06_mongodb.py ../ch04-06-mongodb.mp4
"""
from __future__ import annotations

from explainer import (AMBER, BLUE, GREEN, MUTED, PURPLE, RED, TEAL, Arrow, Bars, Card, Code, Counter, Emoji, Flow,
                       Mark, Node, Panel, Pulse, Text, Video)

v = Video("第 4 章 · 常用工具", "4.6 MongoDB", accent=GREEN, accent2=AMBER)

# ---------------------------------------------------------------- 片头
v.cover("MongoDB", "什么时候值得用文档数据库",
        "商品详情里，手机有芯片，T恤有尺码，图书有作者，每个品类的属性都不一样。这一节讲文档数据库MongoDB，以及什么时候真的值得用它。",
        ["🍃", "📁", "🧾", "⚖️"])

# ---------------------------------------------------------------- 1. 比喻：档案袋
s = v.scene("先打个比方", "每道菜一个档案袋")
s.say("饭馆的总账房用统一的表格，列是固定的。可炒菜要记辣度，饮料要记杯型，套餐要记包含哪几道菜，表格里到处是空格子。")
s.add(Card(300, 250, 440, 100, "统一表格", "编号 · 名称 · 价格 · 辣度 · 杯型 · 套餐内容 …", "📋", BLUE, size=24,
           sub_size=17), at="统一的表格")
s.add(Text(300, 350, "炒菜：杯型 空　饮料：辣度 空", 22, MUTED), at="饮料要记杯型")
s.add(Text(300, 400, "大部分格子空着", 26, RED, bold=True), at="空格子")
s.say("另一个办法是每道菜一个档案袋，卡片上想写什么写什么。要看一道菜，拿出一个袋子就够了。这就是文档数据库。")
bags = [("宫保鸡丁", "辣度：中辣 · 主料：鸡肉", 200, AMBER, "每道菜一个档案袋"),
        ("柠檬茶", "杯型：大杯 · 冰量：少冰", 320, TEAL, "想写什么写什么"),
        ("双人套餐", "包含：3 道菜 · 可换主食", 440, PURPLE, "想写什么写什么")]
bag_cards = [s.add(Card(930, y, 440, 100, title, sub, "📁", col, size=24, sub_size=18), at=key)
             for title, sub, y, col, key in bags]
s.add(Pulse(bag_cards[0], color=GREEN), at="拿出一个袋子")
s.add(Text(640, 570, "一个档案袋 = 一个文档　　一个柜子 = 一个集合", 24, GREEN, bold=True), at="文档数据库")

# ---------------------------------------------------------------- 2. 两种存法
s = v.scene("同一个商品，两种存法", "MySQL 多张表 vs MongoDB 一个文档")
s.say("回到电商。用MySQL规范化建模，商品、属性、SKU、评论要拆成四张表，读一个详情页要查四次，按属性筛选还要一次次JOIN。")
s.add(Panel(330, 365, 500, 330, "MySQL：拆成四张表", BLUE), at="规范化建模")
tables = [("product 商品", 260, "商品、属性"), ("product_attr 属性", 330, "属性、SKU"),
          ("sku 规格和价格", 400, "SKU、评论"), ("review 评论", 470, "评论要拆")]
for name, y, key in tables:
    s.add(Card(330, y, 400, 56, name, "", "🗄️", BLUE, size=21), at=key)
s.add(Counter(330, 580, 0, 4, "{:.0f} 次查询", size=34, color=RED, duration=1.0), at="查四次")
s.say("MongoDB把属性、SKU、评分、最新几条评论，都放进一个文档，一次查询全拿到。")
s.add(Panel(950, 365, 500, 330, "MongoDB：一个文档", GREEN), at="MongoDB把")
fields = [("attrs: [{k, v}, …]", 260, "属性、SKU"), ("skus: [ … ]", 330, "SKU、评分"),
          ("rating: {count, avg}", 400, "评分、最新"), ("latestReviews: [3 条]", 470, "最新几条评论")]
for name, y, key in fields:
    s.add(Card(950, y, 400, 56, name, "", "🍃", GREEN, size=21), at=key)
s.add(Counter(950, 580, 4, 1, "{:.0f} 次查询", size=34, color=GREEN, duration=1.0), at="一次查询")

# ---------------------------------------------------------------- 3. 嵌入还是引用
s = v.scene("嵌入还是引用", "建模最核心的问题")
s.say("MongoDB建模最核心的问题是：嵌入还是引用。SKU一个商品就几个，总是和商品一起读，直接嵌进去，改起来还是单文档的原子操作。")
prod = s.add(Node(640, 210, "商品文档", "📦", AMBER, w=200, h=120), at="嵌入还是引用")
emb = s.add(Card(330, 400, 420, 100, "SKU：嵌入", "一对少 · 总是一起读", "🧩", GREEN, size=24), at="直接嵌进去")
s.add(Flow(s.add(Arrow(prod, emb, color=GREEN), at="直接嵌进去"), color=GREEN, count=2, speed=0.5),
      at="直接嵌进去")
s.add(Text(330, 490, "单文档修改天然原子", 21, GREEN), at="原子操作")
s.say("评论可能有几万条，全塞进去会越来越慢，最后撞上单个文档十六兆的上限。评论要单独放一个集合，用商品ID引用。")
s.add(Card(950, 530, 420, 70, "单文档上限 16MB", "", "⚠️", RED, size=22), at="十六兆")
s.add(Mark(1200, 530, ok=False, size=40), at="十六兆")
ref = s.add(Card(950, 400, 420, 100, "评论：引用", "一对很多 · 单独分页", "🔗", BLUE, size=24), at="单独放一个集合")
s.add(Flow(s.add(Arrow(prod, ref, color=BLUE, dashed=True), at="用商品ID引用"), color=BLUE, count=2, speed=0.5),
      at="用商品ID引用")

# ---------------------------------------------------------------- 4. 三个套路
s = v.scene("三个建模套路", "例子里都用上了")
s.say("例子里用了三个套路。属性模式：各品类的属性统一存成k和v的数组，一个索引就能按任意属性筛选。")
s.add(Card(250, 300, 340, 210, "属性模式", "attrs: [{k, v}]", "🏷️", TEAL, layout="col", size=26, sub_size=19),
      at="属性模式")
s.add(Text(640, 500, "一个 (category, attrs.k, attrs.v) 索引管所有属性", 22, TEAL), at="任意属性")
s.say("计算模式：评分的数量和平均分提前算好。子集模式：只嵌最新三条评论，全部评论另外分页查。")
s.add(Card(640, 300, 340, 210, "计算模式", "rating: {count, sum, avg}", "🧮", AMBER, layout="col", size=26,
           sub_size=19), at="计算模式")
s.add(Card(1030, 300, 340, 210, "子集模式", "latestReviews 只留 3 条", "✂️", PURPLE, layout="col", size=26,
           sub_size=19), at="子集模式")
s.add(Text(640, 560, "详情页一次读完，文档也不会无限变大", 24, GREEN, bold=True), at="另外分页查")

# ---------------------------------------------------------------- 5. Python：按属性筛选 + 执行计划
s = v.scene("按任意属性筛选", "Python 版")
PY = '''flt = {"category": "手机",
       # $elemMatch：k 和 v 必须落在同一个数组元素上
       "attrs": {"$elemMatch": {"k": "芯片", "v": "麒麟 9010"}},
       "skus.price": {"$lte": 3000}}       # 有一个 SKU 不超过 3000 元
docs = db.products.find(flt).limit(5)

# 看执行计划：IXSCAN 是走了索引，COLLSCAN 是全集合扫描
e = db.command("explain", {"find": "products", "filter": flt},
               verbosity="executionStats")
print(e["executionStats"]["totalDocsExamined"])'''
s.say("看Python版：找芯片是麒麟九零一零、三千元以内的手机。数组里的多个条件，要用元素匹配，保证芯片和麒麟落在同一个元素上，不然会查出错配的商品。")
code = s.add(Code(40, 125, 840, 310, PY, "python", "main.py", size=15, type_speed=120), at=0.0)
s.focus(code, [1, 3, 4], at="三千元以内")
s.focus(code, [2, 3], at="元素匹配")
s.say("再看执行计划：用上了复合索引，只扫描了二百二十八个文档；不用索引，三千个全扫一遍。")
s.focus(code, [7, 8, 9, 10], at="执行计划")
s.add(Text(1065, 190, "扫描的文档数", 21, MUTED), at="执行计划")
s.add(Bars(905, 240, [("用索引", 228, GREEN), ("不用索引", 3000, RED)], length=170, bar_h=32, gap=62, size=18,
           label_w=110), at="只扫描了")
s.add(Card(1065, 450, 330, 80, "IXSCAN category_attrs", "命中 34 个", "⚡", GREEN, size=19), at="二百二十八个")

# ---------------------------------------------------------------- 6. Java：事务
s = v.scene("发评论要用事务", "Java 版")
JAVA = '''try (ClientSession session = client.startSession()) {
    session.withTransaction(() -> {
        reviews().insertOne(session, review);
        // 管道更新：数量 +1、总分 + stars、重算平均分、最新评论只留 3 条
        UpdateResult res = products().updateOne(session, eq("_id", pid),
                ratingPipeline(review));
        if (res.getMatchedCount() == 0) {
            throw new ResponseStatusException(HttpStatus.NOT_FOUND, "商品不存在");
        }
        if (fail) {
            throw new IllegalStateException("模拟：写完评论、更新完汇总后，程序出错了");
        }
        return null;
    });
}'''
s.say("看Java版发评论：写评论、更新商品里的评分，是两个集合，要放进一个事务。事务需要副本集，开发时起一个只有一个成员的副本集就行。")
code = s.add(Code(40, 125, 830, 400, JAVA, "java", "MongoDemoService.java", size=14, type_speed=120), at=0.0)
s.focus(code, [3], at="写评论")
s.focus(code, [4, 5, 6], at="更新商品里的评分")
s.add(Card(1065, 220, 320, 90, "副本集 rs0", "单成员也能用事务", "🧩", PURPLE, size=22), at="副本集，")
s.say("成功提交，评论从九条变成十条。中途抛异常，评论和评分一起回滚，还是十条，两边对得上。")
s.add(Counter(1065, 360, 9, 10, "{:.0f} 条评论", size=40, color=GREEN, duration=1.0), at="九条变成十条")
s.focus(code, [10, 11, 12], at="中途抛异常")
s.add(Card(1065, 490, 320, 90, "回滚后仍是 10 条", "评论和评分都没变", "↩️", AMBER, size=22), at="一起回滚")

# ---------------------------------------------------------------- 7. 新品类 + 校验
s = v.scene("上新一个品类", "不改结构，但有规矩")
s.say("上新一个全新品类咖啡豆，带着产地、烘焙度这些新属性，直接插进去，不用改表，马上就能按烘焙度筛选，用的还是原来那个索引。")
bean = s.add(Card(380, 220, 480, 100, "埃塞俄比亚咖啡豆", "产地 · 烘焙度 · 处理法", "☕", AMBER, size=24, sub_size=18),
             at="咖啡豆")
coll = s.add(Node(1000, 220, "products 集合", "🗂️", GREEN, w=240, h=120), at="直接插进去")
s.add(Flow(s.add(Arrow(bean, coll, color=AMBER), at="直接插进去"), color=AMBER, count=2, speed=0.6), at="直接插进去")
s.add(Text(380, 320, "不用 ALTER TABLE", 24, GREEN, bold=True), at="不用改表")
s.add(Card(1000, 370, 420, 80, "IXSCAN category_attrs", "烘焙度 = 浅烘，命中 1 个", "⚡", GREEN, size=20),
      at="原来那个索引")
s.say("灵活不等于没有规矩。给集合加上校验规则，忘了填SKU的商品会被直接拒绝。")
s.add(Card(380, 500, 480, 90, "忘了填 SKU 的商品", "400 文档校验失败", "📦", RED, size=22), at="忘了填SKU")
s.add(Mark(670, 500, ok=False, size=44), at="直接拒绝")
s.add(Card(1000, 500, 420, 90, "$jsonSchema 校验", "name · category · skus 必填", "🛡️", PURPLE, size=22),
      at="校验规则")

# ---------------------------------------------------------------- 8. 对比表
s = v.scene("怎么比", "MySQL JSON 列 · PostgreSQL JSONB · MongoDB")
s.say("放在一起比：MySQL的JSON列和PostgreSQL的JSONB，不用引入新数据库，还能和其他表一起JOIN、用事务；PostgreSQL一个GIN索引就能查任意键。MongoDB一次读完整个文档，还能原生分片，代价是多养一个数据库。")
s.table(80, 150, [240, 280, 280, 320], ["", "MySQL JSON 列", "PostgreSQL JSONB", "MongoDB"],
        [["JOIN 和事务", "完整", "完整", "能做，写起来啰嗦"],
         ["按任意属性查", "生成列 / 多值索引", "GIN 索引一个就够", "属性模式 + 复合索引"],
         ["读一个详情", "JSON 一列 + 其他表", "JSON 一列 + 其他表", "一个文档读完"],
         ["水平扩展", "分库分表", "Citus 等扩展", "原生分片"],
         ["引入成本", "零", "零", "多一个数据库"]],
        ats=["用事务", "任意键", "一次读完", "原生分片", "多养一个数据库"], row_h=64, size=20)

# ---------------------------------------------------------------- 9. 决策树
s = v.scene("怎么选", "")
s.say("怎么选？订单、支付、库存这类核心数据，用关系型数据库，别犹豫。只是有些字段不固定，已经用PostgreSQL就上JSONB，用MySQL就上JSON列。结构多变的数据是系统主体，量大要分片，团队又能运维，才考虑MongoDB，否则先用关系型加JSON列。")
nodes = {
    "q1": (640, 160, "订单 / 支付 / 库存？", "q"),
    "a1": (300, 280, "MySQL / PostgreSQL", "a"),
    "q2": (900, 280, "只是部分字段不固定？", "q"),
    "a2": (640, 410, "JSONB / JSON 列", "a"),
    "q3": (1000, 410, "量大要分片且能运维？", "q"),
    "a3": (840, 535, "MongoDB", "a"),
    "a4": (1110, 535, "关系型 + JSON 列", "a"),
}
edges = [("q1", "a1", "是"), ("q1", "q2", "否"), ("q2", "a2", "是"), ("q2", "q3", "否"), ("q3", "a3", "是"),
         ("q3", "a4", "否")]
s.tree(nodes, edges, ats=["订单、支付", "用关系型数据库", "只是有些字段", "就上JSONB", "结构多变", "才考虑", "否则先用"],
       w=250, h=56, size=19)

# ---------------------------------------------------------------- 10. 总结
s = v.scene("一句话总结", "")
s.say("记住四件事：结构不固定，先看JSON列和JSONB够不够；核心交易数据放关系型数据库；一起读的嵌入，无上限的引用；查询照样要索引，数组条件用元素匹配。代码在仓库里，一条命令就能跑。")
s.bullets(260, 230, [("🧾", "先看 JSON 列 / JSONB 够不够"), ("🏦", "订单、支付、库存放关系型数据库"),
                     ("📦", "一起读的嵌入，无上限的引用"), ("⚡", "每个查询都要索引，数组用 $elemMatch")],
          ats=["够不够", "核心交易", "无上限的引用", "元素匹配"], size=24, gap=70, max_w=760)
s.add(Emoji(1100, 330, "🍃", 96, float_amp=6), at="够不够")
s.add(Emoji(1100, 480, "📁", 80, float_amp=6), at="无上限的引用")

if __name__ == "__main__":
    v.main("../ch04-06-mongodb.mp4")
