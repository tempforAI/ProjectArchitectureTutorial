"""
宏观架构决策树：把第 2 章的九种架构收成一棵可以照着走的树。

它分两部分问你问题：
  第一部分「部署形态」：系统打成几个包、跑成几个进程？结论是单体、模块化单体或微服务之一。
  第二部分「叠加的工具」：事件驱动、CQRS、事件溯源、Serverless、六边形，哪些值得局部用上？
最后输出一个「推荐组合」，每一步都写明理由，并告诉你什么信号出现时该回来再走一遍。

用法（Python 3.12+，只用标准库）：
  python decision_tree.py                       # 交互式，一问一答，输入 y 或 n
  python decision_tree.py --answers n,y,y,n,y,n # 非交互，按提问顺序给出答案
  python decision_tree.py --demo                # 三个预设团队走一遍，最后对比
  python decision_tree.py --print-tree          # 打印整棵树的 mermaid 源码

规则和 Java 版（java/DecisionTree.java）完全一致，输出逐字相同。
"""
from __future__ import annotations

import re
import sys
from dataclasses import dataclass


@dataclass(frozen=True)
class Question:
    text: str
    yes: str          # 答「是」时去哪个节点
    no: str           # 答「否」时去哪个节点
    yes_why: str      # 答「是」意味着什么
    no_why: str


@dataclass(frozen=True)
class Leaf:
    deploy: str       # 部署形态
    detail: str       # 怎么落地
    revisit: str      # 什么信号出现时，回来再走一遍
    distributed: bool # 是否已经是多个服务（决定事件驱动该用什么工具）


# ---------------------------------------------------------------- 第一部分：部署形态

START = "teams"
TREE: dict[str, Question] = {
    "teams": Question(
        "后端能分成 3 个以上、各自独立交付的小组吗？", "signals", "lifetime",
        "多个小组挤在一个部署单元里，才会出现发布排队、互相拖累",
        "一两个小组，一个部署单元完全管得过来"),
    "lifetime": Question(
        "项目要持续迭代一年以上，业务模块超过 3 个吗？", "L_modular", "L_monolith",
        "会长期长大，现在就把模块边界划清，将来拆不拆都主动",
        "小而短的项目，最简单的结构就是最好的结构"),
    "signals": Question(
        "2.10 节的「真信号」出现 3 个以上了吗？（发布互相拖累、流量差异大、故障互相拖累……）", "foundation", "L_modular",
        "痛是真的，而且能用数字说清楚",
        "人多但还不痛，拆分只会让你更慢"),
    "foundation": Question(
        "CI/CD、日志与链路追踪、容器化这些地基都齐了吗？", "legacy", "L_pilot",
        "能承受多个服务的发布、排查和部署成本",
        "地基没打好就拆，会得到难维护的分布式单体"),
    "legacy": Question(
        "要集成很多异构老系统（ERP、财务、银行接口），而且有集中治理要求吗？", "L_micro_integration", "L_micro",
        "老系统要统一接入、统一治理，需要一个集成层",
        "没有沉重的历史包袱，服务之间直接用 HTTP 或 gRPC 和事件"),
}

LEAVES: dict[str, Leaf] = {
    "L_monolith": Leaf(
        "单体（2.1）",
        "一个包、一个库，最快上线。代码按 Controller / Service / Repository 分层（2.2）就够了。",
        "业务模块超过 3 个、开发超过 8 人，或者开始出现「这段代码该放哪」的争论", False),
    "L_modular": Leaf(
        "模块化单体（2.3）",
        "还是一个包、一个库，但按业务分模块，模块之间只走公开接口和事件，用 Spring Modulith 或 import-linter 守住边界。",
        "发布互相拖累、某个模块流量远超其他模块、一个模块出问题拖垮全站，这类信号出现 3 个以上", False),
    "L_pilot": Leaf(
        "模块化单体（2.3），先补地基，最多试点拆一个",
        "主体保持模块化单体；先补齐 CI/CD、链路追踪、容器化，同时挑最独立的一个模块（比如搜索）用绞杀者模式试点（2.10）。",
        "地基补齐、试点服务稳定运行一个月以上，就可以按 2.10 节的排名继续拆", False),
    "L_micro": Leaf(
        "微服务（2.6），用绞杀者模式渐进拆分（2.10）",
        "按业务能力拆服务，每个服务有自己的库；Spring Cloud Gateway 做入口，Nacos 做注册和配置，OpenFeign 或 gRPC 做调用。",
        "一个需求要同时改好几个服务、服务数超过开发人数，说明拆多了，考虑合并（2.10 反向演进）", True),
    "L_micro_integration": Leaf(
        "微服务（2.6）+ 集成层（借鉴 2.5 SOA）",
        "业务按微服务拆；老系统通过 API 网关或集成平台统一接入、做协议转换，但别把业务逻辑塞进总线，那是 ESB 的老问题。",
        "集成层变成所有需求都要改的瓶颈，就把转换逻辑下放回各个服务的防腐层", True),
}


# ---------------------------------------------------------------- 第二部分：叠加的工具

@dataclass(frozen=True)
class Addon:
    key: str
    text: str
    slot: str         # 落在推荐组合的哪一栏
    yes_pick: str
    no_pick: str
    why: str
    needs: str = ""   # 只有前面某个叠加项答「是」时才问


ADDONS = [
    Addon("event", "下单后有多个后续动作（扣库存、加积分、发通知），而且可以晚几秒完成吗？", "通信方式",
          "事件驱动（2.7）", "同步调用为主",
          "后续动作各自订阅事件，下单接口不用等它们，也不用知道它们是谁"),
    Addon("cqrs", "读和写的差别很大吗？（复杂报表、多维搜索，读的量远大于写）", "读写与数据",
          "CQRS（2.8）：写模型和读模型分开", "一套模型读写都用",
          "读模型按页面需要投影成宽表或搜索索引，写模型只管业务规则"),
    Addon("es", "需要知道任意历史时刻的状态、完整审计，或者要能回放重建吗？", "读写与数据",
          "再加事件溯源（2.8）：只存事件，状态靠回放", "",
          "事件就是事实，审计和回放天然就有", needs="cqrs"),
    Addon("serverless", "有定时报表、图片处理、Webhook 这类偶发、短时、无状态的任务吗？", "边角任务",
          "Serverless 函数（2.9）", "跟着主系统一起部署",
          "没请求不花钱，突发时平台自动扩，核心服务不受影响"),
    Addon("hexagonal", "业务规则复杂、要长期维护，或者以后可能换数据库、换外部服务吗？", "代码组织",
          "六边形 / 整洁架构（2.4）", "分层（2.2）",
          "业务核心不依赖框架和数据库，换适配器就能换工具，迁移和测试都容易"),
]

SLOTS = ["部署形态", "代码组织", "通信方式", "读写与数据", "边角任务"]

CHAPTERS = {
    "2.1": "01-monolith.md", "2.2": "02-layered.md", "2.3": "03-modular-monolith.md", "2.4": "04-hexagonal-clean.md",
    "2.5": "05-soa-esb.md", "2.6": "06-microservices.md", "2.7": "07-event-driven.md",
    "2.8": "08-cqrs-event-sourcing.md", "2.9": "09-serverless.md", "2.10": "10-evolution.md",
}

DEMOS = [
    ("社区团购小程序（4 个后端，计划一年内扩到 10 个城市）", "n,y,y,n,y,n"),
    ("成长期电商（28 人，4 个小组，地基未齐）", "y,y,n,y,y,n,y,y"),
    ("大型电商平台（90 人，要接老 ERP）", "y,y,y,y,y,y,y,y,y"),
]


# ---------------------------------------------------------------- 走树

class Answers:
    """答案来源：交互输入，或者 --answers 给的列表"""

    def __init__(self, preset: list[str] | None):
        self.preset = preset
        self.i = 0

    def ask(self, text: str) -> bool:
        if self.preset is None:
            while True:
                raw = input(f"  {text}（y/n）：").strip().lower()
                if raw in ("y", "yes", "是", "n", "no", "否"):
                    return raw in ("y", "yes", "是")
                print("  请输入 y 或 n")
        if self.i >= len(self.preset):
            raise SystemExit(f"答案不够：第 {self.i + 1} 个问题「{text}」没有答案")
        raw = self.preset[self.i].strip().lower()
        self.i += 1
        print(f"  {text}")            # 非交互模式：把问题也打出来，输出才完整
        if raw not in ("y", "n"):
            raise SystemExit(f"答案只能是 y 或 n，第 {self.i} 个是「{raw}」")
        return raw == "y"


def yn(b: bool) -> str:
    return "是" if b else "否"


def walk(answers: Answers) -> tuple[dict[str, str], list[str]]:
    """走一遍树，返回推荐组合和用到的章节"""
    line = "=" * 72
    print(line)
    print("【第一部分：部署形态】系统打成几个包、跑成几个进程？")
    print(line)
    node, n = START, 1
    while node in TREE:
        q = TREE[node]
        ans = answers.ask(f"Q{n} {q.text}")
        print(f"      → {yn(ans)}：{q.yes_why if ans else q.no_why}")
        node = q.yes if ans else q.no
        n += 1
    leaf = LEAVES[node]

    print()
    print(line)
    print("【第二部分：叠加的工具】这些不是台阶，哪一级都能局部用")
    print(line)
    picks = {slot: "" for slot in SLOTS}
    picks["部署形态"] = leaf.deploy
    said_yes: set[str] = set()
    for add in ADDONS:
        if add.needs and add.needs not in said_yes:
            continue
        ans = answers.ask(f"Q{n} {add.text}")
        if ans:
            said_yes.add(add.key)
            pick = add.yes_pick
            if add.key == "event":
                # 同一个「事件驱动」，单体里和多个服务之间用的工具不一样
                pick += "，用" + (" Kafka 或 RabbitMQ" if leaf.distributed else "进程内事件（Spring 事件 / Spring Modulith）")
            print(f"      → 是：{pick}。{add.why}")
            # 事件溯源是叠加在 CQRS 上的，所以接在后面；其他项直接填进自己那一栏
            picks[add.slot] = picks[add.slot] + "；" + pick if add.needs else pick
        else:
            print(f"      → 否：{add.no_pick or '不需要'}")
            if add.no_pick and not picks[add.slot]:
                picks[add.slot] = add.no_pick
        n += 1

    print()
    print("【推荐组合】")
    for slot in SLOTS:
        print(f"  {slot}：{picks[slot]}")
    print(f"\n【怎么落地】\n  {leaf.detail}")
    print(f"\n【什么时候回来再走一遍】\n  {leaf.revisit}")

    # 从推荐组合里找出提到的小节号，按章节顺序列出
    mentioned = set(re.findall(r"2\.\d+", "".join(picks.values()) + leaf.detail))
    used = [f"{sec} → chapters/02-macro/{file}" for sec, file in CHAPTERS.items() if sec in mentioned]
    print("\n【相关章节】")
    for u in used:
        print(f"  {u}")
    print()
    return picks, used


def print_tree() -> None:
    """打印 mermaid 源码，可以直接贴进 Markdown"""
    print("flowchart TD")
    for nid, q in TREE.items():
        print(f'    {nid}{{"{q.text.split("？")[0]}？"}}')
    for lid, leaf in LEAVES.items():
        print(f'    {lid}["{leaf.deploy}"]')
    for nid, q in TREE.items():
        print(f"    {nid} -->|是| {q.yes}")
        print(f"    {nid} -->|否| {q.no}")
    print('    addons["叠加工具：哪种部署形态都能局部用"]')
    for lid in LEAVES:
        print(f"    {lid} --> addons")
    for add in ADDONS:
        src = add.needs or "addons"   # 事件溯源挂在 CQRS 下面
        print(f'    {src} -.->|"{add.text.split("？")[0]}？"| {add.key}["{add.yes_pick}"]')


def main(argv: list[str]) -> None:
    if "--print-tree" in argv:
        print_tree()
        return
    if "--demo" in argv:
        rows = []
        for name, ans in DEMOS:
            print("#" * 72)
            print(f"# {name}　答案：{ans}")
            print("#" * 72)
            picks, _ = walk(Answers(ans.split(",")))
            rows.append((name, picks))
        print("=" * 72)
        print("对比")
        print("=" * 72)
        for name, picks in rows:
            print(f"■ {name}")
            for slot in SLOTS:
                print(f"    {slot}：{picks[slot]}")
        return
    if "--answers" in argv:
        i = argv.index("--answers")
        if i + 1 >= len(argv):
            raise SystemExit("--answers 后面要跟答案，比如 --answers n,y,y,n,y,n")
        walk(Answers(argv[i + 1].split(",")))
        return
    print("回答每个问题，输入 y 或 n。\n")
    walk(Answers(None))


if __name__ == "__main__":
    main(sys.argv[1:])
