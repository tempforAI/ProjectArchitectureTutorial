"""
工具选型小助手（第 4 章 4.11 节配套）

把 4.1 到 4.10 节讲过的工具，整理成「遇到什么问题 → 先考虑什么 → 什么时候别用」，
再按你系统所处的阶段，告诉你哪些现在就该上、哪些可以先缓一缓。

用法（不需要安装任何依赖，Python 3.10+）：
    python tool_selector.py                    交互式问答
    python tool_selector.py table              打印选型总表
    python tool_selector.py stage              打印「小面馆 → 大餐厅 → 连锁店」各阶段的工具清单
    python tool_selector.py search 慢          按关键词查
    python tool_selector.py ask 2 yynnynnnnynynnynn   非交互：阶段 2，按顺序回答每个问题（y 是 / n 否 / - 跳过）

数据在 ../tools.tsv，Java 版和 Python 版共用，改了数据两个版本同时生效。
"""
from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "tools.tsv"
STAGES = {1: "小面馆：单体应用，一两台机器", 2: "大餐厅：拆成几个服务", 3: "连锁店：几十个服务，要弹性"}


@dataclass
class Tool:
    key: str
    area: str          # 领域：缓存、消息、数据库……
    stage: int         # 最早在哪个阶段值得引入
    problem: str       # 遇到什么问题（同时也是问答时的问题）
    first: str         # 先考虑
    alternatives: str  # 备选
    avoid: str         # 什么时候别用
    early: str         # 还没到这个阶段时，用什么更简单的办法
    section: str       # 对应的正文文件


def load(path: Path = DATA) -> list[Tool]:
    tools = []
    lines = [l for l in path.read_text(encoding="utf-8").splitlines() if l and not l.startswith("#")]
    for line in lines[1:]:                       # 第一行是表头
        f = line.split("\t")
        tools.append(Tool(f[0], f[1], int(f[2]), f[3], f[4], f[5], f[6], f[7], f[8]))
    return tools


# ---------- 中文对齐：中文字符占两个英文字符的宽度 ----------
def width(s: str) -> int:
    return sum(2 if ord(ch) >= 0x1100 else 1 for ch in s)


def pad(s: str, w: int) -> str:
    return s + " " * max(0, w - width(s))


# ---------- 四种模式 ----------
def print_table(tools: list[Tool]) -> None:
    area = None
    for t in tools:
        if t.area != area:
            area = t.area
            print(f"\n【{area}】")
        print(f"  问题：{t.problem}")
        print(f"    先考虑：{t.first}    备选：{t.alternatives}")
        print(f"    别用：{t.avoid}")


def print_stages(tools: list[Tool]) -> None:
    for stage, desc in STAGES.items():
        print(f"\n阶段 {stage}  {desc}")
        seen = set()
        for t in tools:
            if t.stage == stage and t.first not in seen:   # 同一个工具解决多个问题时只列一次
                seen.add(t.first)
                print(f"  + {pad(t.first, 40)}{t.area}")
    print("\n说明：每个阶段在前一阶段的基础上增加，「+」表示这个阶段新引入的工具。")


def search(tools: list[Tool], keyword: str) -> None:
    hits = [t for t in tools if keyword.lower() in (t.problem + t.first + t.alternatives + t.area).lower()]
    print(f"包含「{keyword}」的条目：{len(hits)} 个")
    for t in hits:
        print(f"  - {t.problem}\n      → {t.first}（详见 {t.section}）")


def recommend(tools: list[Tool], stage: int, answers: list[str]) -> None:
    now, later = [], []
    for t, a in zip(tools, answers):
        if a != "y":
            continue
        # 有这个症状，但系统还没到该引入这个工具的阶段：先用更简单的办法
        (now if t.stage <= stage else later).append(t)

    print(f"\n你的系统：阶段 {stage}（{STAGES[stage]}）")
    print(f"\n=== 现在就值得引入（{len(now)} 项）===")
    for t in now:
        print(f"  [{t.area}] {t.first}")
        print(f"      因为：{t.problem}")
        print(f"      慎用：{t.avoid}")
        print(f"      详见：chapters/04-tools/{t.section}")
    print(f"\n=== 有这个问题，但可以先缓一缓（{len(later)} 项）===")
    for t in later:
        print(f"  [{t.area}] {t.first}：一般到阶段 {t.stage} 才值得")
        print(f"      先这样做：{t.early}")
    if not now and not later:
        print("\n  没有选中任何问题。没有问题就不要引入新工具，这本身就是最好的架构决策。")
    skipped = sum(1 for a in answers if a not in ("y", "n"))
    if skipped:
        print(f"\n（有 {skipped} 个问题被跳过）")


def interactive(tools: list[Tool]) -> None:
    print("先选你的系统处在哪个阶段：")
    for k, v in STAGES.items():
        print(f"  {k}. {v}")
    stage = 0
    while stage not in STAGES:
        raw = input("输入 1、2 或 3：").strip()
        stage = int(raw) if raw.isdigit() else 0
    print("\n下面每个问题回答 y（是）或 n（否），直接回车表示跳过，输入 q 提前结束。")
    answers = []
    for i, t in enumerate(tools, 1):
        raw = input(f"{i:>2}/{len(tools)} {t.problem} ").strip().lower()
        if raw == "q":
            break
        answers.append(raw if raw in ("y", "n") else "-")
    recommend(tools, stage, answers)


def main(argv: list[str]) -> None:
    tools = load()
    mode = argv[0] if argv else "interactive"
    if mode == "table":
        print_table(tools)
    elif mode == "stage":
        print_stages(tools)
    elif mode == "search" and len(argv) > 1:
        search(tools, argv[1])
    elif mode == "ask" and len(argv) > 2:
        recommend(tools, int(argv[1]), list(argv[2].lower()))
    elif mode == "interactive":
        interactive(tools)
    else:
        print(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
