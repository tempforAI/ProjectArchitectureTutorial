"""
第 4 章第 9 节视频：Docker 与 Kubernetes，从「能跑」到「能扩」（约 4 分半）

预览：python ch04_09_docker_kubernetes.py --preview /tmp/p.png
生成：python ch04_09_docker_kubernetes.py ../ch04-09-docker-kubernetes.mp4
"""
from explainer import (AMBER, BLUE, GREEN, MUTED, ORANGE, PURPLE, RED, TEAL, Arrow, Bubble, Card, Code, Counter,
                       Emoji, Flow, Mark, Node, Panel, Pulse, Text, Video)

v = Video("第 4 章 · 常用工具", "4.9 Docker 与 Kubernetes", accent=BLUE, accent2=TEAL)

v.cover("Docker 与 Kubernetes", "从「能跑」到「能扩」",
        "这一节讲Docker和Kubernetes。Docker让程序在哪都能跑，Kubernetes让成百上千个程序自动扩、自动修、不停机发布。",
        ["🐳", "📦", "☸️", "📈"])

# ---------------------------------------------------------------- 1. 比喻
s = v.scene("先打个比方", "标准料理包和运营总监")
s.say("连锁店开了五十家，同一份菜谱，城东偏咸，城西偏甜。原因是酱油牌子不同，锅的火力也不同。")
for i, (n, sub, col) in enumerate([("城东店", "偏咸", RED), ("城西店", "偏甜", AMBER), ("城北店", "正好", GREEN)]):
    s.add(Card(190, 190 + i * 125, 230, 95, n, sub, "🍲", col, size=22), at="五十家")
s.say("总部的办法是做标准料理包：食材、调料、菜谱一起封装，分店拆开加热，味道一模一样。这就是Docker镜像。")
pack = s.add(Node(560, 315, "标准料理包", "📦", BLUE, w=210, h=150, sub="Docker 镜像"), at="标准料理包")
s.add(Bubble(560, 160, "代码 + 运行环境 + 依赖", w=290, color=BLUE, tail="down"), at="食材")
s.say("店多了，还需要一位运营总监。你只说，每家店至少两个厨师，忙了最多加到十个。谁病了他安排人顶上，哪家忙了他调人过去。这就是Kubernetes。")
boss = s.add(Node(960, 315, "运营总监", "🧑‍💼", TEAL, w=210, h=150, sub="Kubernetes"), at="运营总监")
a = s.add(Arrow(pack, boss, color=TEAL, label="交给它调度"), at="运营总监")
s.add(Flow(a, color=TEAL, count=2, speed=0.5, icon="📦"), at="运营总监")
s.add(Bubble(960, 520, "至少 2 个，最多 10 个", w=280, color=TEAL, tail="up"), at="至少两个")

# ---------------------------------------------------------------- 2. 痛点
s = v.scene("没有容器的时候", "在我电脑上明明能跑")
s.say("没有容器时，部署商品服务要登录每台服务器装环境。一台是JDK十七，一台是JDK十一，启动就报错。Python服务需要三点一二，服务器上却是三点八。")
srv = [("服务器 1", "JDK 17 正常", GREEN), ("服务器 2", "JDK 11 报错", RED), ("服务器 3", "Python 3.8 版本不对", RED)]
for i, (n, sub, col) in enumerate(srv):
    s.add(Card(240 + i * 400, 220, 300, 110, n, sub, "🖥️", col, size=24), at=["部署", "JDK十一", "三点八"][i])
s.add(Bubble(640, 390, "在我电脑上明明能跑！", w=330, color=AMBER, tail=None, icon="😩"), at="三点八")
s.say("就算部署好了，大促要扩容，得提前几天买机器；半夜进程挂了，得有人爬起来重启；发布新版本，还要一台台停机替换。")
for i, (ic, t) in enumerate([("🛒", "扩容要提前几天"), ("🌙", "半夜手动重启"), ("⏸️", "发布要停机")]):
    s.add(Card(240 + i * 400, 530, 320, 90, t, "", ic, ORANGE, size=23), at=["扩容", "半夜", "发布新版本"][i])

# ---------------------------------------------------------------- 3. Docker 三个概念
s = v.scene("Docker 的三个概念", "镜像 · 容器 · 仓库")
s.say("Docker里先有Dockerfile，它是制作料理包的菜谱。执行构建，得到镜像，镜像是只读的，带版本号。")
df = s.add(Node(170, 260, "Dockerfile", "📜", MUTED, w=190, h=130, sub="菜谱"), at="Dockerfile")
img = s.add(Node(480, 260, "镜像", "📦", BLUE, w=190, h=130, sub="product:1.0.0"), at="得到镜像")
s.add(Arrow(df, img, label="build"), at="执行构建")
s.say("镜像推送到仓库，任何一台机器都能拉下来。把镜像跑起来，就是容器，同一个镜像可以同时跑很多个。")
reg = s.add(Node(800, 260, "镜像仓库", "🏬", PURPLE, w=190, h=130, sub="Harbor / Hub"), at="推送到仓库")
a = s.add(Arrow(img, reg, label="push", color=PURPLE), at="推送到仓库")
s.add(Flow(a, color=PURPLE, count=1, speed=0.6, icon="📦"), at="推送到仓库")
for i in range(3):
    c = s.add(Card(1120, 150 + i * 110, 200, 85, f"容器 {i + 1}", "运行中", "🐳", GREEN, size=21), at="很多个")
    s.add(Arrow(reg, c, color=GREEN, width=2), at="很多个")
s.say("容器不是虚拟机。它和宿主机共用一个系统内核，本质上是一个被隔离起来的普通进程，所以秒级启动，体积也小得多。")
s.add(Card(330, 520, 430, 100, "虚拟机：每道菜盖一间厨房", "分钟级启动 · 几个 GB", "🏠", MUTED, size=21),
      at="不是虚拟机")
s.add(Card(900, 520, 470, 100, "容器：一间厨房隔出很多灶台", "秒级启动 · 几十到几百 MB", "🔥", GREEN, size=21),
      at="普通进程")

# ---------------------------------------------------------------- 4. Dockerfile
s = v.scene("写好一个 Dockerfile", "多阶段 · 缓存 · 非 root")
s.say("看示例里Java版的Dockerfile。第一阶段用Maven编译，第二阶段只拷贝编译好的产物，JDK和Maven留在第一阶段丢掉，镜像小了很多。")
dfile = """FROM maven:3.9-eclipse-temurin-17 AS build
COPY pom.xml .
RUN mvn -q dependency:go-offline   # 依赖单独一层
COPY src ./src
RUN mvn -q package -DskipTests

FROM eclipse-temurin:17-jre         # 只要 JRE
COPY --from=build /src/target/extracted/ ./
USER app                            # 不用 root
ENV JAVA_TOOL_OPTIONS="-XX:MaxRAMPercentage=75"
ENTRYPOINT ["java", "...JarLauncher"]"""
c = s.add(Code(40, 125, 720, 420, dfile, "docker", "java/Dockerfile", size=18, type_speed=90), at="Dockerfile")
s.focus(c, [1, 7, 8], at="第二阶段")
s.add(Card(1020, 200, 400, 95, "多阶段构建", "镜像约 131MB", "✂️", BLUE, size=22), at="镜像小了")
s.say("先拷依赖清单再拷源码，只改代码时依赖那一层直接用缓存，重建只要几秒。")
s.focus(c, [2, 3, 4], at="依赖清单")
s.add(Card(1020, 320, 400, 95, "依赖层缓存", "改代码重建几秒", "⚡", GREEN, size=22), at="直接用缓存")
s.say("用普通用户运行。启动命令写成数组形式，Java就是一号进程，能收到停止信号，优雅停机才有效。")
s.focus(c, [9, 11], at="普通用户")
s.add(Card(1020, 440, 400, 95, "非 root + 数组启动", "安全 · 收得到 SIGTERM", "🛡️", TEAL, size=22),
      at="一号进程")

# ---------------------------------------------------------------- 5. K8s 声明式与对象
s = v.scene("Kubernetes：你说要什么", "声明期望，它负责做到")
s.say("Kubernetes是声明式的。你不用说启动一个容器，而是写下期望：商品服务要两个副本。控制器不停地对比，实际少了就补，多了就删。")
dep = s.add(Node(200, 250, "Deployment", "📋", PURPLE, w=220, h=130, sub="replicas: 2"), at="两个副本")
pods = [s.add(Card(620 + i * 230, 250, 190, 95, f"Pod {i + 1}", "就绪", "🐳", GREEN, size=22), at="两个副本")
        for i in range(2)]
for p in pods:
    s.add(Arrow(dep, p, color=PURPLE, dashed=True, width=2), at="控制器")
s.say("删掉一个Pod试试，几秒后它自己补了回来。")
s.add(Mark(620, 205, ok=False, size=44), at="删掉")
s.add(Card(1080, 250, 190, 95, "Pod 3", "新补的", "🐳", TEAL, size=22), at="补了回来")
s.add(Pulse(pods[1], TEAL, duration=2), at="补了回来")
s.say("别人怎么找到这些Pod？靠Service，它有固定的名字，只把请求转给就绪的Pod。外面的请求从Ingress进来。配置放在ConfigMap里，注入成环境变量。")
ing = s.add(Card(200, 500, 220, 90, "Ingress", "集群大门", "🚪", AMBER, size=22), at="Ingress")
svc = s.add(Card(620, 500, 230, 90, "Service", "固定名字 · 负载均衡", "🔀", BLUE, size=21), at="靠Service")
a1 = s.add(Arrow(ing, svc, color=AMBER), at="Ingress")
s.add(Flow(a1, color=AMBER, count=2, speed=0.6, icon="📨"), at="Ingress")
s.add(Arrow(svc, pods[0], color=BLUE, width=2), at="只把请求")
s.add(Card(1080, 500, 230, 90, "ConfigMap", "配置注入", "🗒️", TEAL, size=22), at="ConfigMap")

# ---------------------------------------------------------------- 6. 三种探针 + Java 代码
s = v.scene("三种探针", "启动 · 就绪 · 存活")
s.say("Kubernetes会定期给容器体检，有三种。启动探针问：启动完了吗？就绪探针问：现在能接客吗？失败了只是暂停转发流量。存活探针问：卡死了吗？失败了才重启。")
s.add(Card(1040, 190, 420, 100, "启动探针", "启动慢的 Java 一定要配", "🚀", BLUE, size=22), at="启动探针")
s.add(Card(1040, 320, 420, 100, "就绪探针", "失败：摘掉流量，不重启", "🍽️", GREEN, size=22), at="就绪探针")
s.add(Card(1040, 450, 420, 100, "存活探针", "失败：重启容器", "💓", RED, size=22), at="存活探针")
s.say("Java版用一个自定义的健康指示器，挂在就绪探针上。刚启动时先预热几秒，返回暂停服务；也可以手动下线。注意它只影响就绪，不影响存活。")
java = """@Component("traffic")
public class TrafficSwitch implements HealthIndicator {
  private volatile Instant readyAt;   // 启动完成后开始预热
  private volatile boolean manualOff;

  @Override
  public Health health() {
    if (!warmedUp())
      return Health.outOfService()
          .withDetail("reason", "warming_up").build();
    if (manualOff)
      return Health.outOfService()
          .withDetail("reason", "manual_off").build();
    return Health.up().build();
  }
}"""
c = s.add(Code(40, 125, 760, 480, java, "java", "TrafficSwitch.java", size=17, type_speed=110), at="健康指示器")
s.focus(c, [7, 8, 9], at="预热")
s.focus(c, [10, 11, 12], at="手动下线")
s.add(Bubble(1040, 590, "数据库检查别放进存活探针", w=360, color=RED, tail=None, icon="⚠️"), at="不影响存活")

# ---------------------------------------------------------------- 7. 优雅停机 + Python
s = v.scene("优雅停机：一个请求都不丢", "preStop + SIGTERM")
s.say("发布新版本时要停掉旧Pod。摘除流量和发停止信号是同时开始的，摘除需要一点时间生效。所以先睡五秒，再发停止信号，应用把手上的请求做完才退出。")
steps = [("① preStop 睡 5 秒", "等摘除生效", AMBER), ("② 收到 SIGTERM", "不再接新请求", BLUE),
         ("③ 做完手上的请求", "最多 20 秒", GREEN), ("④ 超过 30 秒强杀", "兜底", RED)]
for i, (t, sub, col) in enumerate(steps):
    s.add(Card(185 + i * 305, 200, 280, 100, t, sub, "", col, size=21),
          at=["先睡五秒", "再发停止信号", "做完才退出", "做完才退出"][i])
s.say("Python版的就绪探针也很简单，能接客返回两百，预热中或者下线了返回五零三。启动时加上优雅停机的超时参数。实测停止时，正在跑的两秒请求照样返回成功。")
py = """@app.get("/actuator/health/readiness")
def readiness():
    ok, reason = traffic_status()
    if ok:
        return {"status": "UP"}
    return JSONResponse(status_code=503,
        content={"status": "OUT_OF_SERVICE", "reason": reason})

# Dockerfile:
# CMD ["uvicorn", "app.main:app", ..., "--timeout-graceful-shutdown", "20"]"""
c = s.add(Code(40, 345, 820, 265, py, "python", "python/app/main.py", size=16, type_speed=110), at="Python版")
s.focus(c, [4, 5, 6, 7], at="五零三")
s.focus(c, [10], at="超时参数")
s.add(Bubble(1060, 470, "长请求 200，停机约 2.7 秒", w=340, color=GREEN, tail=None, icon="✅"), at="照样返回成功")

# ---------------------------------------------------------------- 8. HPA
s = v.scene("自动扩容 HPA", "大促来了，自己加人")
s.say("最后是自动扩缩。HPA按CPU使用率调整副本数，公式是：当前副本数，乘以当前使用率，除以目标使用率。两个副本，CPU用到一百五十，目标六十，就扩到五个。")
s.add(Text(640, 190, "期望副本 = 当前副本 × 当前使用率 ÷ 目标使用率", 28, BLUE, bold=True), at="公式")
s.add(Text(640, 260, "2 × 150% ÷ 60% = 5", 30, AMBER, bold=True), at="两个副本")
for i in range(5):
    s.add(Card(240 + i * 200, 380, 170, 90, f"Pod {i + 1}", "", "🐳", GREEN if i < 2 else TEAL, size=22),
          at="两个副本" if i < 2 else "扩到五个")
s.add(Counter(640, 520, 2, 5, fmt="副本 {:.0f}", size=40, color=TEAL, duration=2.0), at="扩到五个")
s.say("前提是容器写了CPU的requests，它是使用率的分母，忘了写，HPA就不工作。扩容要快，缩容要慢，观察五分钟再减，避免来回抖动。")
s.add(Bubble(640, 600, "没写 requests.cpu → HPA 显示 unknown", w=470, color=RED, tail=None, icon="⚠️"), at="忘了写")

# ---------------------------------------------------------------- 9. 工具对比
s = v.scene("工具怎么选", "点名常见的工具")
s.say("点名常见工具。Docker几乎人人都用，Podman是它的替代品。Compose适合单机和开发环境。Kubernetes是集群编排的标准。"
      "不想自己运维，就用云托管的Kubernetes；小团队可以直接用Serverless容器，只交镜像。yaml用Kustomize或Helm来管理。")
s.table(50, 130, [210, 290, 330, 350],
        ["工具", "做什么", "特点", "适合"],
        [["Docker", "构建和运行容器", "事实标准，生态最大", "几乎所有团队"],
         ["Podman", "Docker 替代品", "无守护进程，默认非 root", "安全要求高"],
         ["Compose", "单机多容器", "一个文件起整套环境", "开发、测试、单机"],
         ["Kubernetes", "集群编排", "扩缩、自愈、滚动发布", "服务多、要弹性"],
         ["云托管 K8s", "ACK · TKE · EKS", "不用维护控制面", "想用 K8s 不想运维"],
         ["Serverless 容器", "SAE · Cloud Run", "只交镜像，能缩到 0", "小团队、流量起伏大"],
         ["Helm / Kustomize", "管理 yaml", "模板 / 补丁", "多环境部署"]],
        ats=["Docker几乎", "Podman", "Compose", "标准", "云托管", "Serverless", "Kustomize"], row_h=60, size=20)

# ---------------------------------------------------------------- 10. 决策
s = v.scene("什么时候该上 Kubernetes", "")
s.say("什么时候该上Kubernetes？只有一两台机器，用Compose就够了。需要多机和弹性，但团队小、没人运维，选Serverless容器。服务多、有人维护，再上云托管的Kubernetes。")
s.tree({"q": (640, 160, "需要多机、自动扩缩、不停机？", "q"),
        "a": (250, 320, "否：Docker + Compose", "a"),
        "b": (900, 320, "服务多、有人运维？", "q"),
        "c": (650, 490, "否：Serverless 容器", "a"),
        "d": (1080, 490, "是：云托管 Kubernetes", "a")},
       [("q", "a", "否"), ("q", "b", "是"), ("b", "c", "否"), ("b", "d", "是")],
       ats=["什么时候", "Compose就够了", "需要多机", "Serverless容器", "云托管"], w=330, h=66, size=20)
s.say("不过Docker几乎总是值得的，成本低，收益大。数据库优先用云托管服务，Kubernetes先只跑无状态的服务。")
s.add(Bubble(250, 500, "Docker 化：几乎总是值得", w=340, color=GREEN, tail=None, icon="🐳"), at="几乎总是值得")

# ---------------------------------------------------------------- 11. 总结
s = v.scene("一句话总结", "")
s.say("总结一下。Docker是标准料理包，解决能跑；Kubernetes是运营总监，解决能扩。镜像要多阶段构建、非root运行；探针要分开；停机要优雅；HPA别忘了requests。代码在仓库里，动手试一试。")
s.add(Emoji(190, 300, "🐳", 110, float_amp=5), at="料理包")
s.add(Emoji(190, 470, "☸️", 110, float_amp=5), at="运营总监")
s.bullets(320, 200, [("📦", "Docker：同一个镜像，到哪都一样"),
                     ("✂️", "多阶段构建、依赖缓存、非 root"),
                     ("🩺", "就绪和存活分开，Java 加启动探针"),
                     ("🛬", "preStop + 优雅停机，发布不丢请求"),
                     ("📈", "HPA 按 requests 算使用率")],
          ats=["解决能跑", "多阶段", "探针要分开", "停机要优雅", "HPA别忘了"], size=24, max_w=860, gap=80)

if __name__ == "__main__":
    v.main("../ch04-09-docker-kubernetes.mp4")
