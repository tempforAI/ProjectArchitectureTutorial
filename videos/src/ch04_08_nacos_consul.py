"""
第 4 章第 8 节视频：注册中心与配置中心（Nacos、Consul，约 4 分钟）

预览：python ch04_08_nacos_consul.py --preview /tmp/p.png
生成：python ch04_08_nacos_consul.py ../ch04-08-nacos-consul.mp4
"""
from explainer import (AMBER, BLUE, GREEN, MUTED, ORANGE, PINK, PURPLE, RED, TEAL, Arrow, Bars, Bubble, Card,
                       Code, Emoji, Flow, Mark, Node, Panel, Pulse, Text, Video)

v = Video("第 4 章 · 常用工具", "4.8 注册中心与配置中心", accent=PURPLE, accent2=TEAL)

v.cover("注册中心与配置中心", "Nacos · Consul：服务在哪里，配置怎么改",
        "这一节讲注册中心和配置中心。服务多了以后，谁在哪里、谁还活着、配置怎么改才不用重启，都靠它们。",
        ["📒", "🧭", "📢", "🔁"])

# ---------------------------------------------------------------- 1. 比喻
s = v.scene("先打个比方", "连锁店的通讯录和公告栏")
s.say("餐厅开成了连锁店。每家分店开业时，到总部通讯录登记地址，关门时注销。总部还会定期打电话问一句：还在营业吗？")
book = s.add(Node(640, 250, "总部通讯录", "📒", PURPLE, w=210, h=140, sub="注册中心"), at="总部通讯录")
shops = []
for i, (n, col) in enumerate([("城东店", GREEN), ("城西店", GREEN), ("城北店", GREEN)]):
    shops.append(s.add(Card(200, 170 + i * 130, 200, 90, n, "营业中", "🏪", col, size=22), at="每家分店"))
for c in shops:
    a = s.add(Arrow(c, book, color=GREEN, width=2.5), at="登记地址")
    s.add(Flow(a, color=GREEN, count=1, speed=0.5), at="登记地址")
s.add(Arrow(book, shops[1], color=AMBER, curve=0.25, dashed=True, label="还在营业吗？"), at="打电话")
s.say("配送员要找中央厨房，先翻通讯录，只会查到正在营业的那几家。打折活动贴在总部公告栏，公告一换，所有分店的屏幕马上跟着变。")
rider = s.add(Node(1080, 250, "配送员", "🛵", BLUE, w=170, h=130, sub="调用方"), at="配送员")
s.add(Arrow(rider, book, label="查地址"), at="翻通讯录")
board = s.add(Node(640, 470, "总部公告栏", "📢", TEAL, w=210, h=120, sub="配置中心"), at="公告栏")
s.add(Bubble(1000, 480, "今天全场八折！", w=220, color=TEAL, tail="left"), at="公告一换")
for c in shops:
    s.add(Arrow(board, c, color=TEAL, dashed=True, width=2), at="马上跟着变")

# ---------------------------------------------------------------- 2. 痛点
s = v.scene("没有注册中心时", "地址写死在配置里")
s.say("上一节的网关，把商品服务的两个地址写死在了配置里。两台还好，真实系统里有几十个服务，每个服务几台到几十台。")
s.add(Code(60, 140, 520, 200, "product-service:\n  - uri: http://10.0.0.5:9000\n  - uri: http://10.0.0.6:9000\n# 加机器？改配置，重新发布\n# 挂一台？手动删掉，再发布",
           "yaml", "application.yml", size=19, type_speed=70), at="写死")
for i in range(6):
    s.add(Card(760 + (i % 3) * 170, 190 + (i // 3) * 130, 150, 100, f"实例 {i + 1}", "", "🖥️", GREEN, size=20,
               layout="col"), at="几十台")
s.say("双十一要扩容，加一台就得改配置、重新发布。半夜一台机器坏了，请求还在往它那里发。云上和容器里，IP还会随时变。")
s.add(Mark(1100, 320, ok=False, size=50), at="坏了")
s.add(Bubble(320, 450, "信息是动态的，却写在了静态配置里", w=420, color=RED, tail=None, icon="⚠️"), at="随时变")

# ---------------------------------------------------------------- 3. 注册中心五个动作
s = v.scene("注册中心怎么工作", "注册 · 体检 · 发现 · 调用 · 注销")
s.say("注册中心的工作可以拆成五个动作。第一步，库存服务启动时，把自己的名字、地址、端口登记到注册中心。")
reg = s.add(Node(640, 200, "注册中心", "🧭", PURPLE, w=220, h=130, sub="Consul / Nacos"), at="五个动作")
inv = s.add(Node(1040, 450, "库存服务", "📦", GREEN, w=200, h=130, sub="10.0.0.5:8080"), at="库存服务")
order = s.add(Node(240, 450, "订单服务", "🧾", BLUE, w=200, h=130, sub="调用方"), at="五个动作")
r1 = s.add(Arrow(inv, reg, color=GREEN, label="① 注册", curve=-0.15), at="登记")
s.add(Flow(r1, color=GREEN, count=1, speed=0.6), at="登记")
s.say("第二步，注册中心每隔五秒去访问它的健康接口，做一次体检。不健康的实例会被摘掉。")
s.add(Arrow(reg, inv, color=AMBER, label="② 体检", curve=-0.15, dashed=True), at="第二步")
s.add(Pulse(inv, AMBER, duration=3), at="体检")
s.say("第三步，订单服务按服务名，问注册中心要一份健康实例名单，缓存在本地。第四步，从名单里挑一个，直接调用。")
r3 = s.add(Arrow(order, reg, color=BLUE, label="③ 发现"), at="第三步")
s.add(Flow(r3, color=BLUE, count=1, speed=0.6), at="问注册中心")
r4 = s.add(Arrow(order, inv, color=AMBER, label="④ 直接调用"), at="第四步")
s.add(Flow(r4, color=AMBER, count=2, speed=0.5, icon="📨"), at="直接调用")
s.say("第五步，实例正常关闭时主动注销，调用方马上就不会再调它了。")
s.add(Bubble(1040, 600 - 40, "⑤ 下线前主动注销", w=240, color=GREEN, tail="up"), at="第五步")

# ---------------------------------------------------------------- 4. 健康检查摘除效果
s = v.scene("健康检查：坏了自动摘掉", "示例代码实测")
s.say("看示例代码的效果。四个库存实例，两个Java、两个Python，注册在同一个服务名下。用服务名调用八次，每个实例两次。")
names = ["java-1", "java-2", "python-1", "python-2"]
icards = [s.add(Card(170 + i * 310, 200, 260, 90, f"inventory-{n}", "健康", "☕" if "java" in n else "🐍",
                     GREEN, size=21), at="四个库存实例") for i, n in enumerate(names)]
s.add(Bars(160, 360, [("java-1", 2, GREEN), ("java-2", 2, GREEN), ("python-1", 2, GREEN), ("python-2", 2, GREEN)],
           max_value=4, length=300, bar_h=30, gap=52, size=20, label_w=130, unit=" 次"), at="调用八次")
s.say("把java-1的健康接口弄成返回503。几秒之内，Consul就把它从健康名单里摘掉了，再调用八次，它一次都没被选中。")
s.add(Mark(285, 170, ok=False, size=44), at="503")
s.add(Bars(720, 360, [("java-1", 0, RED), ("java-2", 3, GREEN), ("python-1", 2, GREEN), ("python-2", 3, GREEN)],
           max_value=4, length=300, bar_h=30, gap=52, size=20, label_w=130, unit=" 次"), at="再调用八次")
s.add(Text(320, 600, "摘除前", 22, MUTED), at="再调用八次")
s.add(Text(880, 600, "摘除后", 22, MUTED), at="再调用八次")

# ---------------------------------------------------------------- 5. 配置中心
s = v.scene("配置中心：改配置不用重启", "长轮询，一变就推")
s.say("再看配置中心。运营想在晚上八点打开秒杀开关，难道八点整去发版？有了配置中心，在网页上改一个值就行。")
cc = s.add(Node(260, 340, "配置中心", "📢", TEAL, w=220, h=150, sub="flash-sale: true"), at="配置中心")
s.add(Emoji(260, 180, "🧑‍💻", 70, float_amp=3), at="运营")
s.add(Bubble(420, 170, "晚上八点打开秒杀", w=230, color=AMBER, tail="left"), at="八点")
ins = [s.add(Card(950, 170 + i * 115, 330, 90, f"库存实例 {i + 1}", "日常价", "📦", BLUE, size=22), at="网页上改")
       for i in range(4)]
s.say("服务这边用长轮询：发一个请求问，配置变了吗？配置中心先不回答，挂着等，一旦配置变了，立刻返回。所以几秒内，所有实例都拿到了新值。")
for c in ins:
    a = s.add(Arrow(cc, c, color=TEAL, width=2.5), at="立刻返回")
    s.add(Flow(a, color=TEAL, count=1, speed=0.7, icon="📄"), at="立刻返回")
for i in range(4):
    s.add(Card(950, 170 + i * 115, 330, 90, f"库存实例 {i + 1}", "双十一秒杀，全场五折", "📦", ORANGE, size=22),
          at="所有实例")
s.say("我们的示例里，Java版大约一到两秒生效，Python版用阻塞查询，零点一秒就生效了。")
s.add(Bubble(560, 560, "Java 约 1.7 秒 · Python 约 0.1 秒", w=380, color=GREEN, tail=None, icon="⏱️"), at="一到两秒")

# ---------------------------------------------------------------- 6. Java 代码
s = v.scene("Java：加依赖、写配置", "Spring Cloud Consul")
s.say("Java版几乎不写代码。加上Consul的两个依赖，在配置文件里写上服务名、健康检查路径和体检间隔。")
yml = """spring:
  application:
    name: inventory-service       # 服务名
  config:
    import: "optional:consul:"    # 从 Consul 读配置
  cloud:
    consul:
      discovery:
        health-check-path: /actuator/health
        health-check-interval: 5s
        query-passing: true       # 只要健康实例！
      config:
        watch:
          delay: 1000             # 每秒检查一次"""
c1 = s.add(Code(50, 125, 640, 480, yml, "yaml", "application.yml", size=18, type_speed=90), at="Java版")
s.focus(c1, [2, 3, 8, 9, 10], at="服务名")
s.say("有一个坑一定要记住：查询健康实例的开关默认是关的，不打开的话，挂掉的实例也会被返回。")
s.focus(c1, [11], at="一个坑")
s.add(Bubble(990, 220, "query-passing 默认 false", w=310, color=RED, tail=None, icon="⚠️"), at="默认是关的")
s.say("调用时，给RestClient加上LoadBalanced注解，地址里直接写服务名，框架会替你换成真实的地址。")
java = """@Bean
@LoadBalanced
RestClient.Builder lb() {
  return RestClient.builder();
}
// 地址里写服务名，不写 IP
client.get()
  .uri("http://inventory-service/stock/1")"""
c2 = s.add(Code(730, 300, 510, 300, java, "java", "AppConfig.java", size=17, type_speed=80), at="RestClient")
s.focus(c2, [2, 8], at="服务名")

# ---------------------------------------------------------------- 7. Python 代码
s = v.scene("Python：直接调 HTTP 接口", "看清底层在做什么")
s.say("Python版没有用第三方库，直接调Consul的HTTP接口。你会看到，监听配置就是一个循环：带上版本号去问，没变化就挂着等，变了就换上新配置。")
py = """async def watch_config():
    index = 0
    while True:
        # 带上版本号：没变化就挂着等，最多 30 秒
        text, new_index = await consul.get_kv(
            CONFIG_KEY, index=index)
        if new_index != index:
            apply_config(text)   # 整体替换成新配置
        index = new_index"""
c3 = s.add(Code(50, 125, 700, 330, py, "python", "python/app/main.py", size=18, type_speed=80), at="Python版")
s.focus(c3, [3, 4, 5, 6], at="一个循环")
s.focus(c3, [7, 8], at="换上新配置")
s.say("注册也只是一个请求：告诉Consul服务名、地址、端口，以及每五秒来访问哪个健康接口。")
s.add(Card(980, 210, 420, 100, "PUT /v1/agent/service/register", "名字 · 地址 · 端口 · 体检规则", "📝", GREEN,
           size=19), at="注册")
s.add(Card(980, 350, 420, 100, "GET /v1/health/service/…", "?passing=true 只要健康的", "🔍", BLUE, size=19),
      at="每五秒")
s.add(Card(980, 490, 420, 100, "GET /v1/kv/…?index=…", "阻塞查询，变了才返回", "📄", TEAL, size=19),
      at="健康接口")

# ---------------------------------------------------------------- 8. CAP
s = v.scene("为什么说注册中心要选 AP", "宁可旧一点，不能没有")
s.say("挑注册中心时常听到CAP。网络断开的时候，只能二选一：要么宁可不回答，保证一致；要么先给一份可能旧的名单，保证可用。")
s.add(Card(330, 260, 440, 150, "选 C：宁可不回答", "名单拿不到，所有调用全停", "🛑", RED, size=26), at="宁可不回答")
s.add(Card(950, 260, 440, 150, "选 A：先给旧名单", "最坏调到刚挂的实例，重试换一个", "🟢", GREEN, size=26),
      at="可能旧的")
s.say("对注册中心来说，可用更重要。拿到一份几秒前的名单，最多调失败一次再重试；拿不到名单，整个系统就停了。")
s.add(Mark(950, 420, ok=True, size=60), at="可用更重要")
s.table(140, 470, [250, 250, 250, 250], ["Eureka", "Nacos 临时实例", "Consul", "ZooKeeper"],
        [["AP", "AP", "CP", "CP"]], ats=["整个系统"], row_h=52, size=21)

# ---------------------------------------------------------------- 9. 工具对比
s = v.scene("工具怎么选", "点名常见的七个")
s.say("最后点名常见工具。Nacos注册和配置二合一，国内Java团队首选。Consul轻量，多语言友好。"
      "Eureka已经停止开发，新项目别选；ZooKeeper和etcd更适合做分布式协调；Apollo配置管理最完善。如果已经上了Kubernetes，先用它自带的。")
s.table(50, 130, [230, 260, 300, 390],
        ["工具", "能做什么", "特点", "适合"],
        [["Nacos", "注册 + 配置", "控制台好用，配置功能强", "国内 Java / Spring Cloud"],
         ["Consul", "注册 + KV 配置", "轻量，健康检查强", "多语言、轻量部署"],
         ["Eureka", "只做注册", "AP，已停止开发", "老项目"],
         ["ZooKeeper", "分布式协调", "CP，偏重", "Dubbo 老项目、选主"],
         ["etcd", "分布式 KV", "Kubernetes 的大脑", "K8s 生态"],
         ["Apollo", "只做配置", "灰度、权限、审计最完善", "配置要求极高"],
         ["K8s 自带", "Service + ConfigMap", "零额外组件", "已上 Kubernetes"]],
        ats=["Nacos", "Consul", "Eureka", "ZooKeeper", "etcd", "Apollo", "Kubernetes"], row_h=60, size=20)

# ---------------------------------------------------------------- 10. 决策
s = v.scene("什么时候该引入", "")
s.say("什么时候该引入？单体应用、两三个服务、实例固定，用域名加负载均衡器就够了。已经在Kubernetes上，先用它自带的服务发现和ConfigMap。")
s.tree({"q": (640, 160, "服务间调用多、实例常变？", "q"),
        "a": (250, 320, "否：域名 + 负载均衡器", "a"),
        "b": (900, 320, "已经在 Kubernetes 上？", "q"),
        "c": (650, 490, "是：Service + ConfigMap", "a"),
        "d": (1080, 490, "否：Nacos / Consul", "a")},
       [("q", "a", "否"), ("q", "b", "是"), ("b", "c", "是"), ("b", "d", "否")],
       ats=["什么时候", "单体应用", "已经在", "先用它自带", None], w=320, h=66, size=20)
s.say("其他情况，Java团队选Nacos，多语言选Consul。还要记住，生产配置改一下，所有实例几秒内同时生效，所以一定要审批、灰度、能回滚。")
s.add(Bubble(250, 500, "动态配置：威力大，风险也大", w=300, color=RED, tail=None, icon="⚠️"), at="审批")

# ---------------------------------------------------------------- 11. 总结
s = v.scene("一句话总结", "")
s.say("总结一下。注册中心是通讯录，让服务按名字找到彼此，坏了自动摘掉；配置中心是公告栏，改配置不用重启。两者Nacos和Consul都能做。代码在仓库里，动手试一试。")
s.add(Emoji(200, 300, "📒", 110, float_amp=5), at="通讯录")
s.add(Emoji(200, 470, "📢", 110, float_amp=5), at="公告栏")
s.bullets(320, 200, [("🧭", "注册中心：注册、体检、发现、注销"),
                     ("🩺", "健康检查检查真实依赖，查询只要健康实例"),
                     ("🔁", "配置中心：长轮询，几秒生效，不用重启"),
                     ("🛡️", "生产配置：审批、灰度、能回滚"),
                     ("💻", "docker compose up --build 跑起来")],
          ats=["注册中心是", "坏了自动", "配置中心是", "都能做", "代码在仓库"], size=24, max_w=860, gap=80)

if __name__ == "__main__":
    v.main("../ch04-08-nacos-consul.mp4")
