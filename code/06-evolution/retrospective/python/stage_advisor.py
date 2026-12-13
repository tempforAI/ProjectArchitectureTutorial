"""
演进阶段顾问：把第 6 章「十年演进」收成一个可以照着用的小工具。

你输入系统现在的几个指标（日活、数据库 CPU、P99、研发人数、发布回滚次数、大促峰值……）
和已经做过的改造（缓存、消息队列、微服务、限流熔断），它告诉你：
  1. 你现在在第几步（v1 到 v5）；
  2. 每一步的信号有没有出现：该做了、临近警戒线、还早，或者「可能做早了」；
  3. 下一步做什么，不做会怎样，做了要付出什么代价。

规则全部来自第 6 章每一节 ADR 里写的「重新评估的信号」，阈值是教程里的经验值，
你可以按自己团队的情况改 STEPS 里的数字。

用法（Python 3.12+，只用标准库）：
  python stage_advisor.py                                  # 交互式，一项一项问，回车用默认值
  python stage_advisor.py --metrics db_cpu=85,read_p99=1200 # 非交互，没给的项用默认值
  python stage_advisor.py --demo                           # 故事里五个年份 + 一个反面例子走一遍
  python stage_advisor.py --list                           # 列出所有指标的名字、含义和默认值

规则和 Java 版（java/StageAdvisor.java）完全一致，输出逐字相同。
"""
from __future__ import annotations

import sys
from dataclasses import dataclass
from decimal import Decimal


# ---------------------------------------------------------------- 指标


@dataclass(frozen=True)
class Metric:
    key: str
    question: str
    unit: str
    default: float
    flag: bool = False  # True 表示是「做没做过」的 y/n 问题


METRICS = [
    Metric("dau", "日活多少万人？", "万", 1),
    Metric("read_qps", "晚高峰商品详情（读接口）每秒多少请求？", " QPS", 20),
    Metric("db_cpu", "晚高峰数据库 CPU 百分之多少？", "%", 10),
    Metric("read_p99", "商品详情 P99 多少毫秒？", " ms", 80),
    Metric("write_p99", "下单 / 支付回调 P99 多少毫秒？", " ms", 300),
    Metric("downstream_incidents", "最近一个月，短信、物流这类下游出故障拖垮主流程几次？", " 次", 0),
    Metric("devs", "后端研发多少人？", " 人", 3),
    Metric("rollbacks", "上个季度因为别人的改动，发布被回滚或推迟几次？", " 次", 0),
    Metric("peak_ratio", "大促预估峰值是压测容量的几倍？（比如 1 万 ÷ 2500 = 4）", " 倍", 0.1),
    Metric("cascade_incidents", "最近半年，一个服务变慢拖垮整站几次？", " 次", 0),
    Metric("has_cache", "已经用 Redis 做缓存了吗？", "", 0, True),
    Metric("has_mq", "已经用 Kafka 之类的消息队列做异步了吗？", "", 0, True),
    Metric("has_services", "已经按业务拆成多个服务了吗？", "", 0, True),
    Metric("has_resilience", "已经有限流、熔断、降级了吗？", "", 0, True),
]
BY_KEY = {m.key: m for m in METRICS}


def fmt(x: float) -> str:
    """85.0 打印成 85，0.5 打印成 0.5：和 Java 的 BigDecimal.stripTrailingZeros 一致"""
    s = format(Decimal(repr(x)).normalize(), "f")
    return s


# ---------------------------------------------------------------- 每一步的信号


@dataclass(frozen=True)
class Check:
    key: str
    op: str          # ">="、">" 或 "<"
    limit: float

    def hit(self, m: dict[str, float]) -> bool:
        v = m[self.key]
        if self.op == ">=":
            return v >= self.limit
        if self.op == ">":
            return v > self.limit
        return v < self.limit

    def describe(self, m: dict[str, float]) -> str:
        unit = BY_KEY[self.key].unit
        name = LABELS[self.key]
        if BY_KEY[self.key].flag:
            return f"{name}：{'是' if m[self.key] >= 1 else '否'}"
        return f"{name} {fmt(m[self.key])}{unit}（线：{self.op} {fmt(self.limit)}{unit}）"


# 打印信号时用的短名字
LABELS = {
    "dau": "日活", "read_qps": "详情读请求", "db_cpu": "数据库 CPU", "read_p99": "详情 P99",
    "write_p99": "下单 P99", "downstream_incidents": "下游拖垮主流程", "devs": "研发人数",
    "rollbacks": "季度回滚", "peak_ratio": "大促峰值 / 容量", "cascade_incidents": "雪崩事故", "has_services": "已经拆成多个服务",
}


@dataclass(frozen=True)
class Signal:
    mode: str               # "any"：任一条命中就算；"all"：全部命中才算
    checks: list[Check]

    def hits(self, m: dict[str, float]) -> list[str]:
        got = [c.describe(m) for c in self.checks if c.hit(m)]
        if self.mode == "all" and len(got) < len(self.checks):
            return []
        return got


def any_of(*checks: Check) -> Signal:
    return Signal("any", list(checks))


def all_of(*checks: Check) -> Signal:
    return Signal("all", list(checks))


@dataclass(frozen=True)
class Step:
    version: str
    title: str
    short: str              # 「已经做了」那一行用的短名字
    flag: str               # 对应「做没做过」的指标
    fire: Signal            # 命中就该做了
    near: Signal            # 到了警戒线的 70% 左右：开始准备方案
    small: Signal           # 规模还很小：已经做了的话，多半是做早了
    action: str             # 该做什么
    cost: str               # 做了要付出什么
    too_early: str          # 过早做会怎样
    too_late: str           # 太晚做会怎样


STEPS = [
    Step("v2", "6.2 加 Redis 缓存", "Redis 缓存", "has_cache",
         any_of(Check("db_cpu", ">=", 70), Check("read_p99", ">", 500)),
         any_of(Check("db_cpu", ">=", 50), Check("read_p99", ">=", 350)),
         all_of(Check("read_qps", "<", 200), Check("db_cpu", "<", 50)),
         "热点读走 Cache Aside（先读缓存，没有再查库并回填），过期时间加随机值防雪崩",
         "多一个要运维的 Redis；缓存和数据库会短暂不一致，要想好更新策略",
         "12 QPS 的系统带着 Redis 上线，开发变慢，提升没人感受得到",
         "数据库 CPU 长期打满，大促当晚数据库被读请求打挂"),
    Step("v3", "6.3 加 Kafka 做异步", "Kafka 异步", "has_mq",
         any_of(Check("write_p99", ">", 1000), Check("downstream_incidents", ">=", 1)),
         # 第一年回调也要 800 毫秒，但每天几百单没人在意，所以「临近」还要看规模
         all_of(Check("write_p99", ">=", 700), Check("dau", ">=", 10)),
         all_of(Check("dau", "<", 10), Check("write_p99", "<", 700), Check("downstream_incidents", "<", 1)),
         "主流程只做必须同步的事，发「订单已支付」事件，积分、短信、物流各自消费，消费端做幂等",
         "从强一致变成最终一致；要处理重复消息、积压、死信",
         "每天几百单却要伺候 Kafka 集群、写幂等、查 lag，3 个人里 1 个整天在管中间件",
         "物流一抖，用户付了钱订单还是待支付，客服被打爆，还要人工补单"),
    Step("v4", "6.4 拆成微服务", "微服务", "has_services",
         # 两条都要有：人多但发布不打架，说明模块化单体还管得住
         all_of(Check("devs", ">=", 30), Check("rollbacks", ">=", 3)),
         any_of(Check("devs", ">=", 20), Check("rollbacks", ">=", 3)),
         all_of(Check("devs", "<", 15)),
         "按业务边界拆，数据库跟着拆；先拆改动最频繁的，用绞杀者模式一步步迁，跨服务写用 Saga",
         "网络调用、分布式事务、数据迁移；至少 1 到 2 人专职基础设施",
         "8 个人维护十几个服务，一个需求改五个仓库，分布式事务的坑一个不少",
         "40 个人挤一个仓库，每周一个发布窗口，一个模块出错全站回滚"),
    Step("v5", "6.5 限流、熔断、降级", "限流熔断降级", "has_resilience",
         any_of(Check("peak_ratio", ">=", 0.8), Check("cascade_incidents", ">=", 1)),
         any_of(Check("peak_ratio", ">=", 0.5)),
         all_of(Check("has_services", "<", 1), Check("peak_ratio", "<", 0.5), Check("cascade_incidents", "<", 1)),
         "网关令牌桶限流，调用方加熔断器，非核心功能准备降级兜底，秒杀走 Redis 预扣 + 异步落库",
         "一部分用户会收到 429；秒杀变成最终一致；参数每次大促前都要压测重调",
         "超时、熔断、降级几乎没有太早；只有限流阈值和秒杀架构，没有真实流量时定不准",
         "大促零点雪崩，整站 502，挂几十分钟"),
]

STAGES = ["v1 一个单体（6.1）", "v2 单体 + Redis 缓存（6.2）", "v3 单体 + Redis + Kafka 异步（6.3）",
          "v4 微服务（6.4）", "v5 微服务 + 限流熔断降级（6.5）"]


# ---------------------------------------------------------------- 判断


def advise(m: dict[str, float]) -> None:
    done = [m[s.flag] >= 1 for s in STEPS]
    stage = 0
    while stage < len(STEPS) and done[stage]:
        stage += 1
    made = ["单体"] + [s.short for s, d in zip(STEPS, done) if d]
    print("==== 你的系统现在在哪 ====")
    print(f"已经做了：{' + '.join(made)}")
    print(f"当前阶段：{STAGES[stage]}")
    if any(done[stage:]):
        print("提醒：你跳过了中间某一步。没关系，顺序不是死的，每一步都只看自己的信号。")
    print()

    print("==== 逐步检查 ====")
    todo: list[tuple[Step, list[str]]] = []
    watch: list[tuple[Step, list[str]]] = []
    early: list[Step] = []
    for step, d in zip(STEPS, done):
        fired = step.fire.hits(m)
        # 已经拆了服务却还没有熔断降级：不管流量多大都该补上，这一步「没有太早」
        if step.version == "v5" and not fired and m["has_services"] >= 1:
            fired = ["已经拆成多个服务：每个远程调用都该有超时、熔断和降级"]
        near = [] if fired else step.near.hits(m)
        print(f"[{step.version}] {step.title}")
        if d and (fired or near):
            print("  状态：已做，信号还在，做得对")
            for h in fired or near:
                print(f"  信号：{h}")
        elif d and step.small.hits(m):
            print("  状态：已做，但规模还很小，可能做早了")
            for h in step.small.hits(m):
                print(f"  规模：{h}")
            print(f"  过早的代价：{step.too_early}")
            early.append(step)
        elif d:
            # 做完以后症状消失是正常的：缓存上了，数据库 CPU 自然就降了
            print("  状态：已做，当初的症状已经消失，继续盯住它的重新评估信号")
        elif fired:
            print("  状态：该做了")
            for h in fired:
                print(f"  信号：{h}")
            print(f"  太晚的代价：{step.too_late}")
            todo.append((step, fired))
        elif near:
            print("  状态：临近警戒线，开始准备方案（从决策到上线通常要几周）")
            for h in near:
                print(f"  信号：{h}")
            watch.append((step, near))
        else:
            print("  状态：还早，别急")
            print(f"  过早的代价：{step.too_early}")
    print()

    print("==== 下一步 ====")
    if todo:
        for i, (step, _) in enumerate(todo, 1):
            print(f"{i}. {step.title}：{step.action}")
            print(f"   要付出的代价：{step.cost}")
        print("记得写一份 ADR：背景（上面的信号）、决定、代价、重新评估的信号。")
    elif watch:
        print("现在不用动架构。盯住这几项，到线就动手：")
        for step, _ in watch:
            print(f"- {step.title}：{step.action}")
    else:
        print("现在的架构够用。把上面这些指标接进监控，设好告警线，比提前改架构更值。")
    if early:
        names = "、".join(step.short for step in early)
        print(f"另外，{names}可能做早了。先别急着推倒重来：算一算它们每月占掉多少人力，")
        print("新功能不要再往上加新组件；等规模上来，它们会变成「做得对」。")


# ---------------------------------------------------------------- 输入


def parse_metrics(text: str) -> dict[str, float]:
    m = {x.key: x.default for x in METRICS}
    for part in filter(None, (p.strip() for p in text.split(","))):
        if "=" not in part:
            raise SystemExit(f"格式应该是 名字=值，比如 db_cpu=85，收到：{part}")
        k, v = (s.strip() for s in part.split("=", 1))
        if k not in BY_KEY:
            raise SystemExit(f"没有这个指标：{k}（用 --list 查看所有指标）")
        try:
            m[k] = parse_value(BY_KEY[k], v)
        except ValueError:
            raise SystemExit(f"值看不懂：{part}")
    return m


def parse_value(metric: Metric, raw: str) -> float:
    raw = raw.strip().lower()
    if metric.flag:
        if raw in ("y", "yes", "1"):
            return 1
        if raw in ("n", "no", "0"):
            return 0
        raise ValueError
    return float(raw)


def interactive() -> dict[str, float]:
    print("回答下面几个问题，直接回车表示用方括号里的默认值。")
    m: dict[str, float] = {}
    for metric in METRICS:
        default = ("y" if metric.default else "n") if metric.flag else fmt(metric.default)
        hint = "（y/n）" if metric.flag else ""
        while True:
            try:
                raw = input(f"  {metric.question}{hint}[{default}]：").strip()
            except EOFError:
                raw = ""
            try:
                m[metric.key] = metric.default if raw == "" else parse_value(metric, raw)
                break
            except ValueError:
                print("  没看懂，请输入数字" + ("，或 y / n" if metric.flag else ""))
    print()
    return m


# ---------------------------------------------------------------- 预设：故事里的五个年份


DEMOS = [
    ("第一年：刚上线，3 个后端",
     "dau=0.5,read_qps=12,db_cpu=5,read_p99=80,write_p99=800,devs=3"),
    ("第二年：日活 30 万，详情页转圈",
     "dau=30,read_qps=1500,db_cpu=85,read_p99=1200,write_p99=850,devs=6,peak_ratio=0.3"),
    ("第三年：物流一慢，支付回调跟着慢",
     "dau=100,read_qps=3000,db_cpu=35,read_p99=60,write_p99=2500,downstream_incidents=2,devs=8,"
     "rollbacks=1,peak_ratio=0.4,has_cache=y"),
    ("第五年：40 人挤一个仓库",
     "dau=300,read_qps=8000,db_cpu=40,read_p99=70,write_p99=300,devs=40,rollbacks=6,peak_ratio=0.5,"
     "has_cache=y,has_mq=y"),
    ("第七年：第一次大促",
     "dau=800,read_qps=20000,db_cpu=45,read_p99=90,write_p99=350,devs=60,rollbacks=1,peak_ratio=4,"
     "cascade_incidents=1,has_cache=y,has_mq=y,has_services=y"),
    ("反面例子：4 个人照着大厂的架构起步",
     "dau=1,read_qps=20,db_cpu=8,read_p99=90,write_p99=200,devs=4,has_cache=y,has_mq=y,has_services=y,"
     "has_resilience=y"),
]


def list_metrics() -> None:
    for x in METRICS:
        default = ("y" if x.default else "n") if x.flag else fmt(x.default)
        print(f"{x.key}={default}  {x.question}")


def main(argv: list[str]) -> None:
    if "--list" in argv:
        list_metrics()
        return
    if "--demo" in argv:
        for name, text in DEMOS:
            print("#" * 72)
            print(f"# {name}")
            print(f"# --metrics {text}")
            print("#" * 72)
            advise(parse_metrics(text))
            print()
        return
    if "--metrics" in argv:
        i = argv.index("--metrics")
        if i + 1 >= len(argv):
            raise SystemExit("--metrics 后面要跟 名字=值,名字=值")
        advise(parse_metrics(argv[i + 1]))
        return
    advise(interactive())


if __name__ == "__main__":
    main(sys.argv[1:])
