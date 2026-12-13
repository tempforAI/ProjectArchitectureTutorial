"""
第 4 章第 5 节视频：Elasticsearch（约 4 分钟）

预览：python ch04_05_elasticsearch.py --preview /tmp/es_p.png
生成：python ch04_05_elasticsearch.py ../ch04-05-elasticsearch.mp4
"""
from __future__ import annotations

from explainer import (AMBER, BLUE, GREEN, MUTED, ORANGE, PINK, PURPLE, RED, TEAL, Arrow, Bars, Bubble, Card, Code,
                       Counter, Emoji, Flow, Mark, Node, Panel, Pulse, Text, Video)

v = Video("第 4 章 · 常用工具", "4.5 Elasticsearch", accent=TEAL, accent2=AMBER)

# ---------------------------------------------------------------- 片头
v.cover("Elasticsearch", "搜索与日志分析",
        "用户搜降噪耳机，标题写的是蓝牙耳机加主动降噪，数据库的LIKE一条都找不到。这一节讲专门干搜索的Elasticsearch。",
        ["🔎", "🗂️", "📜", "⚡"])

# ---------------------------------------------------------------- 1. 比喻：卡片墙
s = v.scene("先打个比方", "点菜台上的关键词卡片墙")
s.say("客人问：有没有辣的、带鸡肉的？账房只能把菜单从头翻到尾。聪明的点菜员在墙上贴了关键词卡片，每张卡片记着包含这个词的菜。")
s.add(Node(170, 330, "客人", "🙋", BLUE, w=160, h=140), at="客人问")
s.add(Bubble(170, 190, "辣的、带鸡肉的？", w=240, color=BLUE, tail="down"), at="带鸡肉的")
cards = [("辣", "宫保鸡丁 · 水煮鱼 · 辣子鸡", 200, RED), ("鸡", "宫保鸡丁 · 辣子鸡 · 白切鸡", 330, AMBER),
         ("鱼", "水煮鱼 · 清蒸鲈鱼", 460, TEAL)]
for word, dishes, y, col in cards:
    s.add(Card(620, y, 420, 100, word, dishes, "🏷️", col, size=24), at="关键词卡片")
s.say("看一眼辣和鸡两张卡片，取交集：宫保鸡丁和辣子鸡，不用翻菜单。这面卡片墙就是倒排索引，点菜员就是Elasticsearch。")
s.add(Pulse((620, 265, 220, 125), color=GREEN), at="取交集")
s.add(Card(1080, 330, 300, 110, "宫保鸡丁 · 辣子鸡", "两张卡都有", "✅", GREEN, size=21), at="宫保鸡丁")
s.add(Text(640, 585, "数据库：编号 → 内容（正排）    ES：词 → 编号（倒排）", 22, MUTED), at="倒排索引")

# ---------------------------------------------------------------- 2. LIKE vs ES
s = v.scene("LIKE 为什么不够", "同一个词，两种结果")
s.say("两万个商品里搜降噪耳机。数据库LIKE要求四个字原样连续出现，标题写的是蓝牙耳机加主动降噪，结果一条都没有。")
s.add(Card(640, 170, 640, 60, "华为 FreeBuds 5 真无线蓝牙耳机 主动降噪", "", "🎧", MUTED, size=21), at="标题")
s.add(Panel(330, 410, 500, 300, "LIKE '%降噪耳机%'", RED), at="数据库LIKE")
s.add(Counter(330, 400, 0, 0, "{:.0f} 条", size=56, color=RED, duration=0.5), at="一条都没有")
s.add(Mark(330, 500, ok=False, size=48), at="一条都没有")
s.say("ES先把搜索词切成词，按词去查卡片墙，找到两千六百多个，还按相关程度排好了序。")
s.add(Panel(950, 410, 500, 300, "ES：按词匹配", GREEN), at="切成词")
s.add(Counter(950, 400, 0, 2662, "{:.0f} 条", size=56, color=GREEN, duration=1.5), at="两千六百多个")
s.add(Text(950, 500, "相关度高的排前面", 24, GREEN, bold=True), at="排好了序")

# ---------------------------------------------------------------- 3. 分词 + mapping
s = v.scene("分词", "中文要单独处理")
s.say("关键在分词。ES默认的分词器把中文切成单字，搜华为会搜出一堆带华字的东西；自带的cjk分词器两个两个地切，能用但会切出垃圾词。")
s.add(Card(640, 165, 380, 60, "华为无线蓝牙耳机", "", "📝", MUTED, size=22), at="关键在分词")
s.add(Card(330, 275, 560, 80, "standard：华 / 为 / 无 / 线 / 蓝 / 牙 …", "按单字切", "✂️", RED, size=20),
      at="切成单字")
s.add(Card(950, 275, 560, 80, "cjk：华为 / 为无 / 无线 / 线蓝 / 蓝牙 …", "两两相连", "✂️", AMBER, size=20),
      at="两个两个地切")
s.say("真实项目用IK分词器，按词典切出华为、无线、蓝牙、耳机。另外字段类型要分清：标题用text要分词，品牌用keyword整个当一个词。")
s.add(Card(640, 400, 640, 80, "IK：华为 / 无线 / 蓝牙 / 耳机", "按词典切，可加自定义词", "📖", GREEN, size=22),
      at="IK分词器")
s.add(Card(400, 530, 380, 80, "text：会分词", "标题 · 描述", "🔤", BLUE, size=22), at="标题用text")
s.add(Card(880, 530, 380, 80, "keyword：不分词", "品牌 · 状态 · 订单号", "🔑", PURPLE, size=22), at="keyword")

# ---------------------------------------------------------------- 4. Python 搜索代码
s = v.scene("商品搜索怎么写", "Python 版")
PY = '''query = {"bool": {
    # must：全文条件，参与打分
    "must": [{"match": {"title": {"query": q, "minimum_should_match": "75%"}}}],
    # filter：只过滤、不打分，还能被缓存
    "filter": [{"range": {"price": {"lte": max_price}}}],
}}
r = es.search(index=ALIAS, query=query, sort=["_score", {"sales": "desc"}],
    post_filter={"term": {"brand": brand}},       # 先聚合、后过滤
    highlight={"fields": {"title": {}}},
    aggs={"brands": {"terms": {"field": "brand"}}})'''
s.say("看Python版的搜索。关键词放在must里，要算相关度；价格这种是或不是的条件放在filter里，不打分，还能缓存。")
code = s.add(Code(40, 125, 860, 300, PY, "python", "main.py", size=15, type_speed=120), at=0.0)
s.focus(code, [2, 3], at="must")
s.focus(code, [4, 5], at="filter")
s.say("品牌放在post_filter，先统计后过滤，选了华为，左边还能看到其他品牌各有多少个。一次请求，结果、高亮、统计全拿到。")
s.focus(code, [8, 9, 10], at="post_filter")
s.add(Bars(915, 200, [("Apple", 170, BLUE), ("漫步者", 168, TEAL), ("索尼", 168, PURPLE), ("华为", 167, ORANGE),
                      ("小米", 155, AMBER)], length=130, bar_h=28, gap=44, size=18, label_w=100),
      at="其他品牌各有多少个")
s.add(Bubble(1100, 470, "降噪【蓝牙耳机】入耳式", w=300, color=AMBER, icon="✨", tail="up"), at="高亮")

# ---------------------------------------------------------------- 5. 双写的问题（Java）
s = v.scene("数据怎么同步到 ES", "双写的坑 · Java 版")
JAVA = '''// 双写：先写主库，提交后再写 ES。两步之间没有事务保护
if (repo.updatePrice(id, price) == 0) {
    throw new ResponseStatusException(HttpStatus.NOT_FOUND, "商品不存在");
}
// 如果这里网络超时、ES 挂了、进程重启……
es.index(id, repo.find(id).orElseThrow());

// 发件箱：改商品和写发件箱在同一个事务里
tx.executeWithoutResult(status -> {
    repo.updatePrice(id, price);
    repo.addOutbox(id);          // 后台线程读发件箱，写 ES，失败就重试
});'''
s.say("数据库才是真相，ES只是副本。最简单的同步是双写：写完数据库再写ES。可如果写ES时超时了，主库是一百九十九，ES还是二百九十九，而且没人知道。")
code = s.add(Code(40, 125, 820, 330, JAVA, "java", "SyncService.java", size=15, type_speed=120), at=0.0)
s.focus(code, [5, 6], at="超时了")
s.add(Card(1060, 220, 300, 90, "主库 ¥199", "", "🗄️", BLUE, size=24), at="一百九十九")
s.add(Card(1060, 340, 300, 90, "ES ¥299", "", "🔎", RED, size=24), at="二百九十九")
s.add(Mark(1245, 340, ok=False, size=40), at="没人知道")
s.say("改成发件箱：改商品和记一条待同步，放在同一个事务里。后台线程按主键读最新数据写ES，失败就下次重试，最多晚一秒。")
s.focus(code, [9, 10, 11, 12], at="同一个事务")
s.add(Card(1060, 490, 300, 90, "1.5 秒后一致", "发件箱自动补上", "✅", GREEN, size=22), at="最多晚一秒")

# ---------------------------------------------------------------- 6. CDC + 别名
s = v.scene("大一点的系统怎么做", "binlog 同步 · 别名切换")
s.say("大一点的系统用Canal或者Debezium，伪装成MySQL的从库读binlog，每一行变更都发到Kafka，同步程序再写进ES。业务代码一行不用改。")
db = s.add(Node(130, 260, "MySQL", "🐬", BLUE, w=150, h=120), at="MySQL")
cdc = s.add(Node(400, 260, "Canal / Debezium", "📡", PURPLE, w=200, h=120), at="Canal")
mq = s.add(Node(680, 260, "Kafka", "📒", AMBER, w=150, h=120), at="Kafka")
w = s.add(Node(920, 260, "同步程序", "⚙️", TEAL, w=160, h=120), at="同步程序")
esn = s.add(Node(1150, 260, "ES", "🔎", GREEN, w=140, h=120), at="写进ES")
for a, b, col, key in [(db, cdc, BLUE, "binlog"), (cdc, mq, PURPLE, "发到Kafka"), (mq, w, AMBER, "同步程序"),
                       (w, esn, TEAL, "写进ES")]:
    s.add(Flow(s.add(Arrow(a, b, color=col), at=key), color=col, count=2, speed=0.5), at=key)
s.say("不管用哪种同步，都要能全量重建：建一个新索引，从数据库写满，再把别名一下切过去，搜索不中断。")
s.add(Card(400, 480, 300, 90, "products_v1", "旧索引", "📦", MUTED, size=22), at="新索引")
s.add(Card(880, 480, 300, 90, "products_v2", "新索引，写满", "📦", GREEN, size=22), at="写满")
s.add(Bubble(640, 560, "别名 products 原子切换", w=320, color=AMBER, icon="🔀", tail="up"), at="别名")

# ---------------------------------------------------------------- 7. 日志
s = v.scene("第二个用途：日志", "ELK")
s.say("ES的第二个用途是日志。每台机器上的Filebeat采集日志，经过Kafka缓冲、Logstash解析，存进ES，用Kibana搜索和画图。")
items = [("服务", "🖥️", BLUE, "每台机器"), ("Filebeat", "🐝", TEAL, "Filebeat"), ("Kafka", "📒", AMBER, "Kafka缓冲"),
         ("Logstash", "🧹", PURPLE, "Logstash"), ("ES", "🔎", GREEN, "存进ES"), ("Kibana", "📊", PINK, "Kibana")]
prev = None
for i, (name, ic, col, key) in enumerate(items):
    n = s.add(Node(120 + i * 208, 280, name, ic, col, w=150, h=120), at=key)
    if prev is not None:
        s.add(Flow(s.add(Arrow(prev, n, color=col), at=key), color=col, count=2, speed=0.6), at=key)
    prev = n
s.say("日志要按天切索引，旧的直接整个删掉。量特别大、只按标签查，Loki或者ClickHouse会便宜很多。")
s.add(Card(380, 480, 420, 90, "按天切索引 · 热温冷分层", "logs-2026.12.13", "🗓️", TEAL, size=22), at="按天切索引")
s.add(Card(900, 480, 420, 90, "Loki / ClickHouse", "量大时更省钱", "💰", AMBER, size=22), at="便宜很多")

# ---------------------------------------------------------------- 8. 对比表
s = v.scene("怎么比", "LIKE · 全文索引 · ES · OpenSearch")
s.say("放在一起比：LIKE和数据库全文索引不用新组件，数据天然一致；ES搜索能力最强，但要单独养一个集群，还要做同步。OpenSearch是从ES分出来的，许可证更宽松。")
s.table(60, 140, [220, 230, 270, 260, 180], ["", "LIKE", "数据库全文索引", "ES", "OpenSearch"],
        [["中文分词", "原样匹配", "ngram / 扩展", "IK 等插件", "IK 等插件"],
         ["相关度", "无", "简单", "最强", "很强"],
         ["分面统计", "GROUP BY", "GROUP BY", "原生", "原生"],
         ["和数据库一致", "天然一致", "天然一致", "要同步", "要同步"],
         ["许可证", "", "", "多种可选", "Apache 2.0"]],
        ats=["不用新组件", "数据天然一致", "搜索能力最强", "要做同步", "许可证更宽松"], row_h=62, size=20)

# ---------------------------------------------------------------- 9. 决策树
s = v.scene("什么时候该引入", "")
s.say("什么时候该引入？后台按名字查一下、几十万条以内，LIKE就够了；几百万条只求能搜到，用数据库全文索引；用户搜索要分词、相关度、分面统计，才上ES。")
nodes = {
    "q1": (640, 160, "给用户用、要相关度排序？", "q"),
    "q2": (330, 280, "数据几十万以内？", "q"),
    "a1": (190, 410, "LIKE 就够了", "a"),
    "a2": (480, 410, "数据库全文索引", "a"),
    "q3": (950, 280, "要分词 · 分面 · 百万级？", "q"),
    "a3": (800, 410, "数据库全文索引", "a"),
    "a4": (1090, 410, "ES / OpenSearch", "a"),
}
edges = [("q1", "q2", "否"), ("q2", "a1", "是"), ("q2", "a2", "否"), ("q1", "q3", "是"), ("q3", "a3", "否"),
         ("q3", "a4", "是")]
s.tree(nodes, edges, ats=["什么时候该引入", "几十万条以内", "LIKE就够了", "数据库全文索引", "用户搜索", "分面统计", "才上ES"],
       w=270, h=58, size=19)
s.add(Text(640, 560, "说不出数据库哪种搜索做不到，就不需要 ES", 24, AMBER, bold=True), at="才上ES")

# ---------------------------------------------------------------- 10. 总结
s = v.scene("一句话总结", "")
s.say("记住四件事：中文一定配好分词器；数据库才是真相，ES随时能重建；同步不要裸双写，用发件箱或者binlog；业务代码只认别名。代码在仓库里，一条命令就能跑。")
s.bullets(300, 230, [("✂️", "中文配 IK 分词器，text 和 keyword 分清"), ("🗄️", "数据库是真相，ES 随时能全量重建"),
                     ("📮", "同步用发件箱或 binlog，别裸双写"), ("🔀", "业务代码只认别名")],
          ats=["分词器", "随时能重建", "发件箱", "只认别名"], size=24, gap=70, max_w=760)
s.add(Emoji(1080, 330, "🔎", 96, float_amp=6), at="分词器")
s.add(Emoji(1080, 480, "🗂️", 80, float_amp=6), at="随时能重建")

if __name__ == "__main__":
    v.main("../ch04-05-elasticsearch.mp4")
