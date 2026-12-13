"""
一键体验脚本：对 Java 版或 Python 版发一组请求，把分词、搜索、LIKE 对比、数据同步、别名切换的效果打印出来。
只用 Python 标准库，不需要安装任何东西。

用法：
    python demo.py                         # 默认测 Python 版（端口 8000）
    python demo.py http://localhost:8080   # 测 Java 版
"""
from __future__ import annotations

import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

BASE = sys.argv[1].rstrip("/") if len(sys.argv) > 1 else "http://localhost:8000"


def call(method: str, path: str, **params) -> dict:
    url = BASE + path + ("?" + urllib.parse.urlencode(params) if params else "")
    req = urllib.request.Request(url, method=method)
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as e:
        raise SystemExit(f"{method} {path} 失败：{e.code} {e.read()[:300]!r}")


def title(text: str) -> None:
    print(f"\n{'=' * 64}\n{text}\n{'=' * 64}")


def main() -> None:
    print(f"目标服务：{BASE}")

    title("0) 建库造数据：主库写 2 万个商品，再批量写进 ES")
    r = call("POST", "/setup", n=20000)
    print(f"  主库 {r['products']} 个商品，ES 索引 {r['index']}（别名 {r['alias']}）写入 {r['indexed']} 个，用时 {r['seconds']} 秒")

    title("1) 分词：倒排索引里存的是「词」，切词的方式决定了能搜到什么")
    r = call("GET", "/analyze", text="华为无线蓝牙耳机")
    print(f"  原文：{r['text']}")
    print(f"  standard 分词器（按单字切）：{r['tokens']['standard']}")
    print(f"  cjk 分词器（两两相连切）：  {r['tokens']['cjk']}")

    title("2) 同一个关键词，数据库 LIKE vs ES")
    for q in ("降噪耳机", "华为 蓝牙耳机", "机械键盘"):
        r = call("GET", "/compare", q=q)
        print(f"  搜「{q}」")
        print(f"    LIKE：命中 {r['like']['total']:>5} 条，前几条：{r['like']['top'][:2]}")
        print(f"    ES  ：命中 {r['es']['total']:>5} 条，前几条：{r['es']['top'][:2]}")

    title("3) 商品搜索：关键词 + 品牌 + 价格区间 + 排序 + 聚合 + 高亮")
    r = call("GET", "/search", q="蓝牙耳机", brand="华为", max_price=500, sort="price_asc", size=3)
    print(f"  搜「蓝牙耳机」，只看华为，500 元以内，价格从低到高：共 {r['total']} 个，ES 耗时 {r['tookMs']} ms")
    for h in r["hits"]:
        print(f"    #{h['id']:<6} ¥{h['price']:<7} 销量 {h['sales']:<6} {h['title']}")
    print(f"  左侧品牌筛选（聚合，不受「华为」条件影响）：{r['brands']}")
    print(f"  价格区间（聚合）：{r['priceRanges']}")

    title("4) 数据同步：改价格之后，ES 里的价格跟上了吗？")
    pid = 5
    before = call("GET", f"/products/{pid}")
    print(f"  商品 #{pid} 当前：主库 ¥{before['dbPrice']}，ES ¥{before['esPrice']}")
    for mode, price in (("dual", 299), ("dual_fail", 199), ("outbox", 99)):
        r = call("PUT", f"/products/{pid}/price", price=price, mode=mode)
        now = call("GET", f"/products/{pid}")
        print(f"  [{mode:<9}] 改成 ¥{price}：主库 {r['db']}，ES {r['es']}")
        print(f"              马上查：主库 ¥{now['dbPrice']}，ES ¥{now['esPrice']}，一致={now['consistent']}，"
              f"发件箱待同步 {now['outboxPending']} 条")
        if mode == "outbox":
            time.sleep(1.5)
            later = call("GET", f"/products/{pid}")
            print(f"              1.5 秒后：主库 ¥{later['dbPrice']}，ES ¥{later['esPrice']}，一致={later['consistent']}")

    title("5) 双写失败留下的不一致，怎么修？全量重建 + 别名切换")
    call("PUT", "/products/6/price", price=1, mode="dual_fail")
    print(f"  商品 #6 双写失败后：{call('GET', '/products/6')}")
    r = call("POST", "/reindex")
    print(f"  重建：{r['old']} → {r['new']}，写入 {r['indexed']} 个，用时 {r['seconds']} 秒，别名原子切换，搜索不中断")
    print(f"  商品 #6 重建后：{call('GET', '/products/6')}")


if __name__ == "__main__":
    main()
