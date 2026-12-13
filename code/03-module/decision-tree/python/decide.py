"""3.7 模块级决策树（Python 版）。

树的内容不写在代码里，写在上一级目录的 decision-tree.txt。
改决策树只改那个文本文件，Java 和 Python 两个脚本同时生效：这本身就是 3.4 节「查表代替分支」的思路。

用法：
    python decide.py                 交互式问答（输入序号；b 返回上一步；q 退出）
    python decide.py --answers 1,2,1 按给定答案直接走到结论，适合写进文档或测试
    python decide.py --list          列出每个结论和到达它的答案
    python decide.py --check         检查树的结构：目标存在、没有孤儿、没有环
"""
from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_TREE = HERE.parent / "decision-tree.txt"
LEAF_FIELDS = ("为什么", "代价", "别过头", "参考", "代码")
REQUIRED_LEAF_FIELDS = ("为什么", "代价", "别过头", "参考")


@dataclass
class Node:
    id: str
    question: str = ""
    options: list[tuple[str, str]] = field(default_factory=list)  # (选项文字, 目标节点)
    conclusion: str = ""
    fields: dict[str, str] = field(default_factory=dict)

    @property
    def is_leaf(self) -> bool:
        return bool(self.conclusion)


@dataclass
class Tree:
    start: str
    nodes: dict[str, Node]


def load_tree(path: Path = DEFAULT_TREE) -> Tree:
    nodes: dict[str, Node] = {}
    order: list[str] = []
    current: Node | None = None
    last_key: str | None = None
    for lineno, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("[") and line.endswith("]"):
            node_id = line[1:-1].strip()
            if node_id in nodes:
                raise ValueError(f"第 {lineno} 行：节点 {node_id} 重复定义")
            current = nodes[node_id] = Node(node_id)
            order.append(node_id)
            last_key = None
            continue
        if current is None:
            raise ValueError(f"第 {lineno} 行：在任何 [节点] 之前出现了内容")
        if line.startswith("问："):
            current.question = line[2:].strip()
        elif line.startswith("- "):
            if "->" not in line:
                raise ValueError(f"第 {lineno} 行：选项缺少 -> 目标")
            text, target = line[2:].rsplit("->", 1)
            current.options.append((text.strip(), target.strip()))
        elif line.startswith("结论："):
            current.conclusion = line[3:].strip()
        else:
            key, sep, value = line.partition("：")
            if sep and key in LEAF_FIELDS:
                current.fields[key] = value.strip()
                last_key = key
            elif last_key:  # 续行：接在上一个字段后面
                current.fields[last_key] += line
            else:
                raise ValueError(f"第 {lineno} 行：看不懂这一行：{line}")
    if not order:
        raise ValueError("决策树是空的")
    return Tree(order[0], nodes)


def validate(tree: Tree) -> list[str]:
    """返回所有结构问题；空列表表示没问题。"""
    errors: list[str] = []
    for node in tree.nodes.values():
        if node.is_leaf and node.question:
            errors.append(f"{node.id}：既是问题又是结论")
        if not node.is_leaf:
            if not node.question:
                errors.append(f"{node.id}：缺少「问：」")
            if len(node.options) < 2:
                errors.append(f"{node.id}：问题至少要有两个选项")
            for _, target in node.options:
                if target not in tree.nodes:
                    errors.append(f"{node.id}：选项指向不存在的节点 {target}")
        else:
            for key in REQUIRED_LEAF_FIELDS:
                if not node.fields.get(key):
                    errors.append(f"{node.id}：结论缺少「{key}」")
    # 从起点出发做深度优先：能发现环，也能找出走不到的节点
    seen: set[str] = set()

    def dfs(node_id: str, stack: tuple[str, ...]) -> None:
        if node_id in stack:
            errors.append("出现环：" + " -> ".join(stack + (node_id,)))
            return
        if node_id not in tree.nodes:
            return
        seen.add(node_id)
        for _, target in tree.nodes[node_id].options:
            dfs(target, stack + (node_id,))

    dfs(tree.start, ())
    for node_id in tree.nodes:
        if node_id not in seen:
            errors.append(f"{node_id}：从起点走不到")
    return errors


def walk(tree: Tree, answers: list[int]) -> tuple[list[tuple[str, str]], Node]:
    """按答案（从 1 开始的序号）走到底，返回 (问答记录, 结论节点)。"""
    node = tree.nodes[tree.start]
    trail: list[tuple[str, str]] = []
    for i, answer in enumerate(answers, 1):
        if node.is_leaf:
            raise ValueError(f"第 {i} 个答案多余：已经到结论「{node.conclusion}」了")
        if not 1 <= answer <= len(node.options):
            raise ValueError(f"第 {i} 个答案 {answer} 超出范围，这一题只有 {len(node.options)} 个选项")
        text, target = node.options[answer - 1]
        trail.append((node.question, text))
        node = tree.nodes[target]
    if not node.is_leaf:
        raise ValueError(f"答案不够，还停在问题「{node.question}」")
    return trail, node


def all_paths(tree: Tree) -> list[tuple[list[int], str]]:
    result: list[tuple[list[int], str]] = []

    def go(node_id: str, answers: list[int]) -> None:
        node = tree.nodes[node_id]
        if node.is_leaf:
            result.append((answers, node_id))
            return
        for i, (_, target) in enumerate(node.options, 1):
            go(target, answers + [i])

    go(tree.start, [])
    return result


def render(trail: list[tuple[str, str]], leaf: Node) -> str:
    lines = ["你的回答："]
    lines += [f"  {q}\n    → {a}" for q, a in trail]
    lines.append("")
    lines.append(f"建议：{leaf.conclusion}")
    for key in LEAF_FIELDS:
        if leaf.fields.get(key):
            lines.append(f"  {key}：{leaf.fields[key]}")
    return "\n".join(lines)


def interactive(tree: Tree, read=input, write=print) -> Node | None:
    """交互式问答。read / write 可以替换，方便测试。"""
    history: list[str] = []
    trail: list[tuple[str, str]] = []
    node = tree.nodes[tree.start]
    while not node.is_leaf:
        write("")
        write(f"【{len(history) + 1}】{node.question}")
        for i, (text, _) in enumerate(node.options, 1):
            write(f"  {i}. {text}")
        raw = read("选一个序号（b 返回，q 退出）：").strip().lower()
        if raw == "q":
            return None
        if raw == "b":
            if history:
                node = tree.nodes[history.pop()]
                trail.pop()
            else:
                write("已经是第一题了。")
            continue
        if not raw.isdigit() or not 1 <= int(raw) <= len(node.options):
            write(f"请输入 1 到 {len(node.options)} 之间的数字。")
            continue
        text, target = node.options[int(raw) - 1]
        history.append(node.id)
        trail.append((node.question, text))
        node = tree.nodes[target]
    write("")
    write(render(trail, node))
    return node


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="3.7 模块级决策树")
    parser.add_argument("--tree", type=Path, default=DEFAULT_TREE, help="决策树文件")
    parser.add_argument("--answers", help="逗号分隔的答案序号，比如 1,2,1")
    parser.add_argument("--list", action="store_true", help="列出所有结论和到达路径")
    parser.add_argument("--check", action="store_true", help="只检查树的结构")
    args = parser.parse_args(argv)

    tree = load_tree(args.tree)
    errors = validate(tree)
    if errors:
        print("决策树有问题：", *errors, sep="\n  ")
        return 1
    if args.check:
        leaves = sum(1 for n in tree.nodes.values() if n.is_leaf)
        print(f"结构正常：{len(tree.nodes) - leaves} 个问题，{leaves} 个结论，{len(all_paths(tree))} 条路径")
        return 0
    if args.list:
        for answers, leaf_id in all_paths(tree):
            print(f"{','.join(map(str, answers)):<8} {tree.nodes[leaf_id].conclusion}")
        return 0
    if args.answers:
        try:
            trail, leaf = walk(tree, [int(x) for x in args.answers.split(",")])
        except ValueError as e:
            print(e)
            return 2
        print(render(trail, leaf))
        return 0
    interactive(tree)
    return 0


if __name__ == "__main__":
    sys.exit(main())
