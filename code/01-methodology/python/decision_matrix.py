"""
加权决策矩阵（Weighted Decision Matrix）

用法：
    python decision_matrix.py ../community-groupbuy.csv

CSV 格式（第一行是表头）：
    质量属性,权重,方案A,方案B,...
    开发速度,5,5,4,...

它做三件事：
1. 算出每个方案的加权总分，并排名；
2. 列出每个方案在每个属性上「得了多少分」，看清楚分数从哪来；
3. 敏感性分析：把每个属性的权重从 1 调到 5，看第一名会不会变。
   如果某个属性的权重稍微一变，结论就翻了，说明这个属性是「关键分歧点」，
   团队要重点讨论它的权重到底该是多少。
"""
from __future__ import annotations

import csv
import sys
from dataclasses import dataclass


@dataclass
class Criterion:
    name: str      # 质量属性名，比如「性能」
    weight: int    # 权重 1~5，越重要越大
    scores: dict[str, int]  # 每个方案在这个属性上的得分 1~5


def load(path: str) -> tuple[list[str], list[Criterion]]:
    with open(path, encoding="utf-8") as f:
        rows = list(csv.reader(f))
    header, body = rows[0], rows[1:]
    options = header[2:]
    criteria = []
    for row in body:
        if not row or not row[0].strip():
            continue
        scores = {opt: int(v) for opt, v in zip(options, row[2:])}
        criteria.append(Criterion(row[0], int(row[1]), scores))
    return options, criteria


def total(option: str, criteria: list[Criterion]) -> int:
    """加权总分 = Σ(属性权重 × 方案在该属性上的得分)"""
    return sum(c.weight * c.scores[option] for c in criteria)


def ranking(options: list[str], criteria: list[Criterion]) -> list[tuple[str, int]]:
    return sorted(((o, total(o, criteria)) for o in options), key=lambda x: -x[1])


def main(path: str) -> None:
    options, criteria = load(path)

    print("=== 1. 加权总分排名 ===")
    for i, (opt, score) in enumerate(ranking(options, criteria), 1):
        print(f"{i}. {opt:<8} {score:>4} 分")

    print("\n=== 2. 分数明细（权重 × 得分）===")
    print(f"{'属性':<8}{'权重':>4}  " + "  ".join(f"{o:>8}" for o in options))
    for c in criteria:
        cells = "  ".join(f"{c.weight * c.scores[o]:>8}" for o in options)
        print(f"{c.name:<8}{c.weight:>4}  {cells}")

    print("\n=== 3. 敏感性分析：单独调整某个属性的权重，第一名会变吗？===")
    baseline_winner = ranking(options, criteria)[0][0]
    for c in criteria:
        original = c.weight
        flips = []
        for w in range(1, 6):
            c.weight = w
            winner = ranking(options, criteria)[0][0]
            if winner != baseline_winner:
                flips.append(f"权重={w} 时第一名变成「{winner}」")
        c.weight = original
        verdict = "；".join(flips) if flips else "无论权重 1~5，第一名都不变"
        print(f"- {c.name}：{verdict}")

    print("\n提示：分数只是讨论的起点。如果前两名差距很小（比如 5% 以内），")
    print("请结合「将来的变化」和「改错的代价」做最终判断，并写进 ADR。")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "../community-groupbuy.csv")
