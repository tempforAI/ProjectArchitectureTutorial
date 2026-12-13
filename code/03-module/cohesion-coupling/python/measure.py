"""
一个很小的「代码体检」工具：用 Python 标准库 ast 解析源码，给每个类量一量内聚和耦合。

运行：python measure.py bad_version.py good_version.py

量的是什么（都是业界常用的指标，这里做了简化）：
  - 行数、方法数：类越大，越可能「什么都管」。
  - LCOM4（方法之间缺乏内聚的程度）：把「用到同一个属性、或者互相调用」的方法连成一组，
    数一数有几组。1 组 = 所有方法围绕同一批数据干活，内聚好；2 组以上 = 这个类里其实藏着几个不相干的类。
  - 直接创建的类：方法里 SomeClass(...) 直接 new 了本文件里的哪些「干活的类」。
    越多，说明它和具体实现绑得越死（耦合高）。数据类（dataclass、Enum）不算。
  - 注入的依赖：构造方法参数里声明的协作者。依赖从外面传进来，换实现时不用改这个类。

真实项目里可以用现成工具：Java 用 SonarQube、IntelliJ 的 Dependency Matrix、ArchUnit；
Python 用 pylint（too-many-*）、radon、import-linter、pydeps。
"""
from __future__ import annotations

import ast
import sys
from dataclasses import dataclass, field


@dataclass
class MethodInfo:
    name: str
    attrs: set[str] = field(default_factory=set)     # 用到的 self.xxx 属性
    calls: set[str] = field(default_factory=set)     # 调用的 self.xxx() 方法


@dataclass
class ClassReport:
    name: str
    lines: int
    methods: list[MethodInfo]
    created: set[str]
    injected: list[str]

    @property
    def lcom4(self) -> int:
        """把方法看成点，共享属性或互相调用就连一条边，数连通块的个数。"""
        ms = [m for m in self.methods if m.name != "__init__"]
        if not ms:
            return 0
        parent = {m.name: m.name for m in ms}

        def find(x: str) -> str:
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x

        for i, a in enumerate(ms):
            for b in ms[i + 1:]:
                if a.attrs & b.attrs or b.name in a.calls or a.name in b.calls:
                    parent[find(a.name)] = find(b.name)
        return len({find(m.name) for m in ms})


def _is_data_class(node: ast.ClassDef) -> bool:
    for d in node.decorator_list:
        name = d.func.id if isinstance(d, ast.Call) and isinstance(d.func, ast.Name) else getattr(d, "id", "")
        if name == "dataclass":
            return True
    return any(getattr(b, "id", "") in ("Enum", "Protocol") for b in node.bases)


def analyze(path: str) -> list[ClassReport]:
    tree = ast.parse(open(path, encoding="utf-8").read())
    classes = [n for n in tree.body if isinstance(n, ast.ClassDef)]
    worker_classes = {c.name for c in classes if not _is_data_class(c)}
    reports = []
    for cls in classes:
        if _is_data_class(cls):
            continue
        methods, created, injected = [], set(), []
        for fn in [n for n in cls.body if isinstance(n, ast.FunctionDef)]:
            info = MethodInfo(fn.name)
            for node in ast.walk(fn):
                if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == "self":
                    info.attrs.add(node.attr)
                if isinstance(node, ast.Call):
                    f = node.func
                    if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) and f.value.id == "self":
                        info.calls.add(f.attr)
                    if isinstance(f, ast.Name) and f.id in worker_classes and f.id != cls.name:
                        created.add(f.id)
            if fn.name == "__init__":
                injected = [a.arg for a in fn.args.args[1:]]
            info.attrs -= {m.name for m in cls.body if isinstance(m, ast.FunctionDef)}
            methods.append(info)
        reports.append(ClassReport(cls.name, cls.end_lineno - cls.lineno + 1, methods, created, injected))
    return reports


def main(paths: list[str]) -> None:
    for path in paths:
        print(f"\n=== {path} ===")
        print("类名" + " " * 22 + " 行数 方法  LCOM4   直接创建的类 / 注入的依赖")   # 中文占两格，手工对齐
        for r in analyze(path):
            n_methods = len([m for m in r.methods if m.name != "__init__"])
            created = "、".join(sorted(r.created)) or "-"
            injected = "、".join(r.injected) or "-"
            flag = "  ⚠️ 内聚差" if r.lcom4 > 1 else ""
            print(f"{r.name:<26}{r.lines:>5}{n_methods:>5}{r.lcom4:>7}   new: {created}  |  注入: {injected}{flag}")


if __name__ == "__main__":
    main(sys.argv[1:] or ["bad_version.py", "good_version.py"])
