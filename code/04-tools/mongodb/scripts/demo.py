"""
一键体验脚本：对 Java 版或 Python 版发一组请求，把文档建模、按属性筛选、事务、聚合、新品类的效果打印出来。
只用 Python 标准库，不需要安装任何东西。

用法：
    python demo.py                         # 默认测 Python 版（端口 8000）
    python demo.py http://localhost:8080   # 测 Java 版
"""
from __future__ import annotations

import json
import sys
import urllib.error
import urllib.parse
import urllib.request

BASE = sys.argv[1].rstrip("/") if len(sys.argv) > 1 else "http://localhost:8000"


def call(method: str, path: str, body: dict | None = None, ok: tuple[int, ...] = (200,), **params) -> tuple[int, dict]:
    url = BASE + path + ("?" + urllib.parse.urlencode(params) if params else "")
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            return resp.status, json.loads(resp.read())
    except urllib.error.HTTPError as e:
        if e.code in ok:
            return e.code, json.loads(e.read())
        raise SystemExit(f"{method} {path} 失败：{e.code} {e.read()[:300]!r}")


def title(text: str) -> None:
    print(f"\n{'=' * 64}\n{text}\n{'=' * 64}")


def main() -> None:
    print(f"目标服务：{BASE}")

    title("0) 建集合、建索引、加校验规则，写入商品和评论")
    _, r = call("POST", "/setup")
    print(f"  商品 {r['products']} 个，评论 {r['reviews']} 条")
    print(f"  索引：{r['indexes']}")

    title("1) 三种商品，三种结构，放在同一个集合里")
    for pid in (1, 2, 3):
        _, p = call("GET", f"/products/{pid}")
        attrs = "、".join(f"{a['k']}={a['v']}" for a in p["attrs"][:3])
        skus = len(p["skus"])
        print(f"  #{pid} [{p['category']}] {p['name']}")
        print(f"      属性：{attrs} …   SKU {skus} 个，例如 {p['skus'][0]}")
        print(f"      评分：{p['rating']}，嵌入最新评论 {len(p['latestReviews'])} 条")

    title("2) 按「任意属性」筛选：手机 + 芯片=麒麟 9010 + 有 SKU 不超过 3000 元")
    _, r = call("GET", "/search")
    print(f"  命中 {r['count']} 个，前两个：{r['sample'][:2]}")
    w, wo = r["withIndex"], r["withoutIndex"]
    print(f"  用索引：  计划 {w['plan']}，扫描文档 {w['docsExamined']} 个")
    print(f"  不用索引：计划 {wo['plan']}，扫描文档 {wo['docsExamined']} 个")

    title("3) 发表评论：事务里写评论 + 更新评分汇总和最新评论")
    _, before = call("GET", "/products/3")
    print(f"  之前：评分 {before['rating']}")
    _, r = call("POST", "/products/3/reviews", {"user": "小王", "stars": 5, "text": "续航很顶"})
    print(f"  成功提交：committed={r['committed']}，评分 {r['rating']}，评论表里 {r['reviewsInDb']} 条")
    print(f"  最新评论第一条：{r['latestReviews'][0]['user']}：{r['latestReviews'][0]['text']}")
    _, r = call("POST", "/products/3/reviews", {"user": "小李", "stars": 1, "text": "这条不会被保存"}, fail="true")
    print(f"  中途出错：committed={r['committed']}（{r['error']}）")
    print(f"  回滚之后：评分 {r['rating']}，评论表里 {r['reviewsInDb']} 条，两边都没变")

    title("4) 评论分页：评论在单独的集合里，按 (productId, createdAt) 索引分页")
    _, r = call("GET", "/products/3/reviews", page=1, size=3)
    print(f"  商品 3 共 {r['total']} 条评论，第 1 页：")
    for it in r["items"]:
        print(f"    {it['stars']} 星  {it['user']}：{it['text']}")

    title("5) 聚合管道")
    _, r = call("GET", "/stats/stars/3")
    print(f"  商品 3 各星级评论数：{r['stars']}")
    _, r = call("GET", "/stats/categories")
    for c in r:
        print(f"  {c['category']}：商品 {c['products']} 个，SKU {c['skus']} 个，"
              f"价格 {c['minPrice']}~{c['maxPrice']}，总库存 {c['stock']}")

    title("6) 新品类：咖啡豆，不用改任何表结构")
    doc = {"_id": 90001, "name": "埃塞俄比亚 耶加雪菲 咖啡豆", "category": "咖啡",
           "attrs": [{"k": "产地", "v": "埃塞俄比亚"}, {"k": "烘焙度", "v": "浅烘"}, {"k": "处理法", "v": "水洗"}],
           "skus": [{"skuId": "90001-1", "spec": {"重量": "227g"}, "price": 88, "stock": 50},
                    {"skuId": "90001-2", "spec": {"重量": "454g"}, "price": 158, "stock": 20}]}
    code, r = call("POST", "/products", doc, ok=(200, 409))
    print(f"  新增咖啡豆：{code} {r}")
    _, r = call("GET", "/search", category="咖啡", attr="烘焙度:浅烘", max_price=100)
    print(f"  马上就能按新属性筛选：烘焙度=浅烘 且 100 元以内，命中 {r['count']} 个，用的计划 {r['withIndex']['plan']}")
    code, r = call("POST", "/products", {"_id": 90002, "name": "忘了填 SKU", "category": "咖啡"}, ok=(400,))
    print(f"  缺少 skus 的文档：{code} {r['detail']}")
    code, r = call("POST", "/products", doc, ok=(409,))
    print(f"  同一个 _id 再插一次：{code} {r['detail']}")


if __name__ == "__main__":
    main()
