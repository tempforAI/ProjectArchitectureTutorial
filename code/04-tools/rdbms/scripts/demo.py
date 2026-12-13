"""
一键体验脚本：对 Java 版或 Python 版发一组请求，把索引、隔离级别、扣库存、JSON 查询的效果打印出来。
只用 Python 标准库，不需要安装任何东西。

用法：
    python demo.py                              # 默认测 Python 版（端口 8000），两个数据库都测
    python demo.py http://localhost:8080        # 测 Java 版
    python demo.py http://localhost:8000 pg     # 只测 PostgreSQL（另一个可选值是 mysql）
"""
from __future__ import annotations

import json
import sys
import urllib.error
import urllib.parse
import urllib.request

BASE = sys.argv[1].rstrip("/") if len(sys.argv) > 1 else "http://localhost:8000"
DBS = [sys.argv[2]] if len(sys.argv) > 2 else ["mysql", "pg"]
NAMES = {"mysql": "MySQL", "pg": "PostgreSQL"}


def call(method: str, path: str) -> dict:
    req = urllib.request.Request(BASE + path, method=method)
    try:
        with urllib.request.urlopen(req, timeout=300) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as e:
        raise SystemExit(f"{method} {path} 失败：{e.code} {e.read()[:300]!r}")


def title(text: str) -> None:
    print(f"\n{'=' * 64}\n{text}\n{'=' * 64}")


def pad(text: str, width: int) -> str:
    """按显示宽度补空格：一个汉字占两格，这样中英文混排也能对齐"""
    import unicodedata
    w = sum(2 if unicodedata.east_asian_width(ch) in "WF" else 1 for ch in text)
    return text + " " * max(width - w, 0)


def show_plan(label: str, part: dict) -> None:
    print(f"  {label}：平均 {part['avgMs']} ms，执行计划：")
    for line in part["plan"]:
        print(f"      {line}")


def run(db: str) -> None:
    name = NAMES[db]
    title(f"[{name}] 0) 建表、造数据")
    r = call("POST", f"/{db}/setup")
    print(f"  orders {r['orders']} 行，product_doc {r['productDocs']} 行，用时 {r['seconds']} 秒")

    title(f"[{name}] 1) 同一条查询，加联合索引前后")
    r = call("GET", f"/{db}/index-demo")
    print(f"  {r['query']}")
    show_plan("没有索引", r["before"])
    show_plan("建了 (user_id, status, created_at) 联合索引", r["after"])
    print(f"  快了大约 {r['speedup']} 倍")

    title(f"[{name}] 2) 隔离级别：A 事务读的过程中，B 改了库存")
    for level in ("READ COMMITTED", "REPEATABLE READ"):
        r = call("GET", f"/{db}/isolation?level={urllib.parse.quote(level)}")
        print(f"  --- {level} ---")
        for s in r["steps"]:
            print(f"    {s}")

    title(f"[{name}] 3) 200 人同时抢 100 件库存")
    labels = {"naive": "朴素写法（先查再写新值）", "pessimistic": "悲观锁 FOR UPDATE",
              "optimistic": "乐观锁 version", "atomic": "条件更新 stock > 0"}
    for mode, label in labels.items():
        r = call("POST", f"/{db}/stock-demo?mode={mode}&buyers=200")
        verdict = "正确" if r["correct"] else f"出错！卖出 {r['sold']} 件，库存却只少了 {100 - r['finalStock']}"
        print(f"  {pad(label, 26)} 卖出 {r['sold']:>3}  剩余 {r['finalStock']:>3}  重试 {r['retries']:>5}  "
              f"{r['ms']:>5} ms  {verdict}")

    title(f"[{name}] 4) JSON 查询：华为品牌并且带 5G 标签")
    r = call("GET", f"/{db}/json-demo")
    print(f"  {r['query']}")
    print(f"  命中 {r['count']} 条。建的索引：")
    for s in r["indexes"]:
        print(f"      {s}")
    show_plan("没有索引", r["before"])
    show_plan("有索引", r["after"])


def main() -> None:
    print(f"目标服务：{BASE}")
    for db in DBS:
        run(db)


if __name__ == "__main__":
    main()
