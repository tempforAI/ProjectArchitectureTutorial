"""
架构演进信号打分器：现在该不该从单体走向微服务？先拆哪个模块？

它从两个方向给你的项目打分：
  拆分压力（0 到 100）：现在的单体让你有多痛。人多、发布排队、构建慢、流量差异大、一个模块拖垮全站……
  拆分准备度（0 到 100）：你有没有能力承受微服务的代价。CI/CD、监控、容器化、运维、模块边界……

两个分数组合起来，落在四个象限之一，给出建议和理由；
再给每个模块打一个「适合先拆出去」的分，排出候选顺序。

用法：
  python evolution_signals.py ../profiles/growing.properties
  python evolution_signals.py ../profiles/*.properties          # 多个画像，最后给一张对比表
  python evolution_signals.py --interactive                     # 一问一答，现场输入

只用标准库，Python 3.10+ 即可运行。分数和阈值是经验值，用来引导讨论，不是标准答案。
"""
import math
import sys
import unicodedata
from dataclasses import dataclass, field

# 拆分压力 / 准备度的分界线
PRESSURE_LOW, PRESSURE_HIGH = 35, 60
READY = 65


def round_half_up(x: float) -> int:
    """四舍五入。Python 自带的 round() 是「银行家舍入」（2.5 → 2），和 Java 的 Math.round 不一样，
    为了让两个版本的分数逐分相同，这里自己写一个"""
    return math.floor(x + 0.5)


@dataclass
class Module:
    name: str
    changes: int          # 每月改动次数
    depends: list[str]    # 依赖哪些模块
    traffic: float        # 相对流量
    owner: str            # 负责团队
    note: str             # 特殊要求（技术栈、合规、扩容……）


@dataclass
class Profile:
    name: str = "未命名项目"
    values: dict = field(default_factory=dict)
    modules: list[Module] = field(default_factory=list)

    def num(self, key: str, default: float = 0) -> float:
        return float(self.values.get(key, default))

    def yes(self, key: str) -> bool:
        return str(self.values.get(key, "no")).strip().lower() in ("yes", "y", "true", "1", "是")


@dataclass
class Signal:
    label: str
    points: int
    max_points: int
    reason: str


# ---------------------------------------------------------------------- 读画像

def load_profile(path: str) -> Profile:
    p = Profile()
    with open(path, encoding="utf-8") as f:
        for raw in f:
            line = raw.split("#", 1)[0].strip()
            if not line or "=" not in line:
                continue
            key, value = (s.strip() for s in line.split("=", 1))
            if key == "module":
                parts = [s.strip() for s in value.split("|")] + [""] * 6
                p.modules.append(Module(parts[0], int(parts[1] or 0),
                                        [d.strip() for d in parts[2].split(",") if d.strip()],
                                        float(parts[3] or 1), parts[4], parts[5]))
            elif key == "name":
                p.name = value
            else:
                p.values[key] = value
    return p


def ask_profile() -> Profile:
    """交互模式：一问一答。直接回车就用括号里的默认值"""
    questions = [
        ("name", "项目名字", "我的项目"),
        ("team_size", "后端开发一共几个人", "20"),
        ("teams", "能独立交付的小组有几个", "3"),
        ("deploys_per_week", "现在每周实际发布几次", "1"),
        ("desired_deploys_per_week", "业务希望每周能发布几次", "5"),
        ("release_conflicts_per_month", "每月因为别人的改动导致发布被拖延或回滚几次", "3"),
        ("build_minutes", "一次完整构建加测试要几分钟", "20"),
        ("cross_module_change_ratio", "一个需求要同时改两个以上模块的比例（0 到 1）", "0.3"),
        ("boundary_violations", "跨模块直接调内部类、直接查别人表的地方有几处", "5"),
        ("whole_system_incidents_per_quarter", "每季度一个模块出问题拖垮整个系统几次", "1"),
        ("peak_traffic_ratio", "最忙模块峰值流量是最闲模块的几倍", "10"),
        ("has_ci_cd", "有自动化构建、测试、发布流水线吗（yes/no）", "no"),
        ("has_monitoring", "有集中日志、指标、链路追踪吗（yes/no）", "no"),
        ("has_containers", "应用容器化、能自动化部署吗（yes/no）", "no"),
        ("ops_engineers", "专职运维或平台工程师有几个", "0"),
        ("on_call", "有值班制度吗（yes/no）", "no"),
        ("domain_stable", "业务边界稳定吗，半年内大方向不变（yes/no）", "yes"),
    ]
    p = Profile()
    print("回答下面的问题，直接回车使用括号里的默认值。\n")
    for key, q, default in questions:
        answer = input(f"{q}（{default}）：").strip() or default
        if key == "name":
            p.name = answer
        else:
            p.values[key] = answer
    return p


# ---------------------------------------------------------------------- 打分

def pressure_signals(p: Profile) -> list[Signal]:
    """拆分压力：现在的单体让你有多痛"""
    s = []
    team = p.num("team_size")
    s.append(Signal("团队规模", 15 if team >= 30 else 8 if team >= 15 else 0, 15,
                    f"{team:g} 人在同一个代码库里" + ("，合并冲突和沟通成本明显上升" if team >= 15 else "，一个代码库完全管得过来")))
    teams = p.num("teams")
    s.append(Signal("独立小组数", 12 if teams >= 4 else 6 if teams >= 3 else 0, 12,
                    f"{teams:g} 个小组" + ("，各自想按自己的节奏发布" if teams >= 3 else "，协调成本不高")))
    conflicts = p.num("release_conflicts_per_month")
    s.append(Signal("发布互相拖累", 15 if conflicts >= 4 else 8 if conflicts >= 2 else 0, 15,
                    f"每月 {conflicts:g} 次发布因为别人的改动被拖延或回滚"))
    actual, desired = max(p.num("deploys_per_week"), 0.1), p.num("desired_deploys_per_week")
    s.append(Signal("发布频率跟不上", 12 if desired / actual >= 3 else 0, 12,
                    f"想每周发 {desired:g} 次，实际只能发 {p.num('deploys_per_week'):g} 次"))
    build = p.num("build_minutes")
    s.append(Signal("构建太慢", 10 if build >= 30 else 5 if build >= 15 else 0, 10,
                    f"一次构建加测试 {build:g} 分钟"))
    ratio = p.num("peak_traffic_ratio", 1)
    s.append(Signal("流量差异大", 16 if ratio >= 20 else 8 if ratio >= 8 else 0, 16,
                    f"最忙模块的峰值是最闲模块的 {ratio:g} 倍" + ("，整体扩容很浪费" if ratio >= 8 else "")))
    incidents = p.num("whole_system_incidents_per_quarter")
    s.append(Signal("故障互相拖累", 10 if incidents >= 2 else 5 if incidents >= 1 else 0, 10,
                    f"每季度 {incidents:g} 次一个模块出问题拖垮全站"))
    special = [m for m in p.modules if m.note]
    s.append(Signal("特殊技术或合规需求", min(10, 5 * len(special)), 10,
                    "、".join(f"{m.name}（{m.note}）" for m in special) if special else "没有模块有特殊要求"))
    return s


def readiness_signals(p: Profile) -> list[Signal]:
    """拆分准备度：你有没有能力承受微服务的代价"""
    s = []
    s.append(Signal("CI/CD 流水线", 20 if p.yes("has_ci_cd") else 0, 20,
                    "有" if p.yes("has_ci_cd") else "没有。服务一多，手工发布会是灾难"))
    s.append(Signal("日志、指标、链路追踪", 20 if p.yes("has_monitoring") else 0, 20,
                    "有" if p.yes("has_monitoring") else "没有。一个请求跨五个服务，出了问题没法查"))
    s.append(Signal("容器化、自动化部署", 12 if p.yes("has_containers") else 0, 12,
                    "有" if p.yes("has_containers") else "没有"))
    ops = p.num("ops_engineers")
    s.append(Signal("运维 / 平台工程师", 10 if ops >= 2 else 5 if ops >= 1 else 0, 10, f"{ops:g} 人"))
    s.append(Signal("值班制度", 5 if p.yes("on_call") else 0, 5, "有" if p.yes("on_call") else "没有"))
    cross = p.num("cross_module_change_ratio", 1)
    s.append(Signal("模块耦合度低", 15 if cross <= 0.2 else 7 if cross <= 0.35 else 0, 15,
                    f"{round_half_up(cross * 100)}% 的需求要同时改多个模块" + ("" if cross <= 0.35 else "，边界还没划清，拆了就是分布式单体")))
    violations = p.num("boundary_violations")
    s.append(Signal("模块边界干净", 10 if violations <= 2 else 4 if violations <= 5 else 0, 10,
                    f"{violations:g} 处跨模块直接调用或直接查表"))
    s.append(Signal("业务边界稳定", 8 if p.yes("domain_stable") else 0, 8,
                    "稳定" if p.yes("domain_stable") else "还在变。边界没定就拆，以后要反复合并重拆"))
    return s


def verdict(pressure: int, readiness: int) -> tuple[str, str]:
    if pressure < PRESSURE_LOW:
        return ("保持单体", "单体还没让你痛，现在拆分只会让你更慢。把它整理成模块化单体（2.3 节），"
                         "给每个模块划清边界，为将来留好退路。")
    if pressure < PRESSURE_HIGH:
        if readiness < READY:
            return ("模块化单体 + 补地基", "已经开始痛了，但还没到非拆不可。先在单体内部划清模块边界，"
                                         "同时把下面缺的基础设施补上。")
        return ("模块化单体为主，试点拆一个", "可以挑排名第一的候选模块，用绞杀者模式试点拆出去，"
                                          "跑顺了再决定要不要继续。其余保持模块化单体。")
    if readiness < READY:
        return ("先补地基，再拆", "单体已经很痛了，但地基没打好。直接拆会得到一个更难维护的分布式单体。"
                              "先补齐下面的缺失项，同时把模块边界理清；补齐之前最多拆一个试点。")
    return ("可以渐进拆分", "压力大，准备也够了。按下面的候选顺序，用绞杀者模式一个一个拆，"
                         "每拆一个都观察一段时间，别一次拆完。")


def rank_modules(p: Profile) -> list[tuple[Module, int, list[str]]]:
    """给每个模块打「适合先拆出去」的分"""
    if not p.modules:
        return []
    max_traffic = max(m.traffic for m in p.modules) or 1
    max_changes = max(m.changes for m in p.modules) or 1
    team_count: dict[str, int] = {}
    for m in p.modules:
        team_count[m.owner] = team_count.get(m.owner, 0) + 1
    ranked = []
    for m in p.modules:
        deps_in = sum(1 for o in p.modules if m.name in o.depends)
        deps_out = len(m.depends)
        reasons = []
        independence = round_half_up(30 / (1 + 0.6 * (deps_in + deps_out)))
        reasons.append(f"依赖 {deps_out} 个模块、被 {deps_in} 个模块依赖（独立性 {independence}/30）")
        traffic = round_half_up(25 * m.traffic / max_traffic)
        if traffic >= 12:
            reasons.append(f"流量占比高，适合单独扩容（{traffic}/25）")
        change = round_half_up(20 * m.changes / max_changes)
        if change >= 10:
            reasons.append(f"改动频繁，独立发布收益大（{change}/20）")
        special = 15 if m.note else 0
        if special:
            reasons.append(f"特殊要求：{m.note}（15/15）")
        own = 10 if team_count.get(m.owner, 0) == 1 and len(team_count) > 1 else 0
        if own:
            reasons.append(f"由「{m.owner}」单独负责，拆出去后归属清楚（10/10）")
        if deps_in >= 2:
            reasons.append(f"注意：被 {deps_in} 个模块依赖，拆出去后这些调用都变成网络调用，建议往后放")
        ranked.append((m, independence + traffic + change + special + own, reasons))
    ranked.sort(key=lambda t: -t[1])
    return ranked


# ---------------------------------------------------------------------- 输出

def pad(text: str, width: int) -> str:
    """按显示宽度补空格：一个汉字占两格，这样对比表才能对齐"""
    w = sum(2 if unicodedata.east_asian_width(ch) in "WF" else 1 for ch in text)
    return text + " " * max(0, width - w)


def bar(points: int, max_points: int, width: int = 10) -> str:
    filled = round_half_up(width * points / max_points) if max_points else 0
    return "█" * filled + "·" * (width - filled)


def report(p: Profile) -> tuple[int, int, str]:
    ps, rs = pressure_signals(p), readiness_signals(p)
    pressure, readiness = sum(x.points for x in ps), sum(x.points for x in rs)
    title, advice = verdict(pressure, readiness)

    print("=" * 72)
    print(f"项目：{p.name}")
    print("=" * 72)
    print(f"\n【拆分压力】{pressure} / 100　　现在的单体让你有多痛")
    for x in ps:
        print(f"  {bar(x.points, x.max_points)} {x.points:>2}/{x.max_points:<2} {x.label}：{x.reason}")
    print(f"\n【拆分准备度】{readiness} / 100　　能不能承受微服务的代价")
    for x in rs:
        print(f"  {bar(x.points, x.max_points)} {x.points:>2}/{x.max_points:<2} {x.label}：{x.reason}")

    print(f"\n【结论】{title}")
    print(f"  {advice}")
    missing = [x for x in rs if x.points < x.max_points]
    if pressure >= PRESSURE_LOW and missing:
        print("\n【先补这些】")
        for x in sorted(missing, key=lambda x: x.points - x.max_points)[:4]:
            print(f"  - {x.label}（{x.points}/{x.max_points}）：{x.reason}")

    ranked = rank_modules(p)
    if ranked and pressure >= PRESSURE_LOW:
        print("\n【先拆哪个】适合先拆出去的模块排名（独立性、流量、改动频率、特殊要求、归属）")
        for i, (m, score, reasons) in enumerate(ranked[:3], 1):
            print(f"  {i}. {m.name}　{score} 分")
            for r in reasons:
                print(f"       - {r}")
        last = ranked[-1]
        print(f"  最不适合先拆：{last[0].name}（{last[1]} 分）")
    if pressure >= PRESSURE_HIGH and readiness >= READY and ranked:
        first = ranked[0][0].name
        print("\n【怎么拆】绞杀者模式，一次只动一个模块")
        print(f"  1. 在单体前面放一个网关，所有请求先经过它（此时全部转发给单体）")
        print(f"  2. 把「{first}」做成新服务，数据先双写或同步，单体里的老代码先不删")
        print(f"  3. 网关按比例把「{first}」的流量切到新服务：1% → 10% → 50% → 100%，随时能切回")
        print(f"  4. 稳定运行一段时间后，删掉单体里的「{first}」代码和表，再开始下一个")
    print()
    return pressure, readiness, title


def main(argv: list[str]) -> None:
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return
    if argv[0] == "--interactive":
        report(ask_profile())
        return
    rows = []
    for path in argv:
        p = load_profile(path)
        rows.append((p.name, *report(p)))
    if len(rows) > 1:
        print("=" * 72)
        print("对比")
        print("=" * 72)
        for name, pressure, readiness, title in rows:
            print(f"  {pad(name, 36)} 压力 {pressure:>3}　准备度 {readiness:>3}　→ {title}")


if __name__ == "__main__":
    main(sys.argv[1:])
