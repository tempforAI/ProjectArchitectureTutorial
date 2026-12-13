"""
一键体验脚本：对 Java 版或 Python 版发一组请求，把 Redis 的五种用法的效果打印出来。
只用 Python 标准库，不需要安装任何东西。

用法：
    python demo.py                 # 默认测 Python 版（端口 8000）
    python demo.py http://localhost:8080   # 测 Java 版
"""
from __future__ import annotations

import json
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

BASE = sys.argv[1].rstrip("/") if len(sys.argv) > 1 else "http://localhost:8000"


def call(method: str, path: str, body: dict | None = None) -> tuple[int, dict]:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status, json.loads(resp.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


def title(text: str) -> None:
    print(f"\n{'=' * 60}\n{text}\n{'=' * 60}")


def main() -> None:
    print(f"目标服务：{BASE}")

    title("1) 缓存：第一次查数据库（慢），第二次查缓存（快）")
    call("DELETE", "/products/1/cache")
    for i in (1, 2):
        _, body = call("GET", "/products/1")
        print(f"第 {i} 次：来源={body['source']:<14} 耗时={body['costMs']} ms")

    title("2) 缓存穿透：查一个不存在的商品 999")
    call("DELETE", "/products/999/cache")
    for i in (1, 2):
        status, body = call("GET", "/products/999")
        detail = body.get("detail", body)
        print(f"第 {i} 次：HTTP {status} 来源={detail['source']:<14} 耗时={detail['costMs']} ms")
    print("第二次直接被「空值缓存」挡住，没有再去打扰数据库。")

    title("3) 缓存击穿：缓存刚失效时，100 个请求同时涌进来")
    for mutex in ("false", "true"):
        call("DELETE", "/products/2/cache")
        call("POST", "/stats/reset")
        with ThreadPoolExecutor(max_workers=100) as pool:
            results = list(pool.map(lambda _: call("GET", f"/products/2?mutex={mutex}"), range(100)))
        sources: dict[str, int] = {}
        for _, body in results:
            sources[body["source"]] = sources.get(body["source"], 0) + 1
        _, stats = call("GET", "/stats")
        label = "不加互斥锁" if mutex == "false" else "加互斥锁  "
        print(f"[{label}] 数据库被查询 {stats['dbQueryCount']:>3} 次，来源分布：{sources}")
    print("加了互斥锁之后，只有 1 个请求去查数据库，其余请求等它把缓存填好。")

    title("4) 计数器 + 排行榜")
    for pid, times in ((3, 5), (5, 8), (7, 2)):
        for _ in range(times):
            call("POST", f"/products/{pid}/view")
    _, rank = call("GET", "/ranking?top=3")
    for row in rank:
        print(f"第 {row['rank']} 名：商品 {row['productId']}，浏览 {row['views']} 次")

    title("5) 秒杀：库存 10 件，50 个用户同时抢（其中有人重复点）")
    call("POST", "/seckill/100/init?stock=10")
    users = [f"user{i % 40}" for i in range(50)]  # 40 个不同用户，有 10 次是重复点击
    with ThreadPoolExecutor(max_workers=50) as pool:
        results = list(pool.map(lambda u: call("POST", f"/seckill/100?userId={u}")[1], users))
    summary: dict[str, int] = {}
    for body in results:
        summary[body["message"]] = summary.get(body["message"], 0) + 1
    print(f"结果统计：{summary}")
    print(f"剩余库存：{min(b['stockLeft'] for b in results)}（不会出现负数，也不会超卖）")

    title("6) 分布式锁：同一个订单同时点了 3 次「支付」")
    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(lambda _: call("POST", "/orders/A1001/pay"), range(3)))
    for status, body in results:
        print(f"HTTP {status}：{body.get('message') or body.get('detail')}")

    title("7) 限流：连续请求 7 次，每 10 秒最多 5 次")
    for i in range(1, 8):
        status, body = call("GET", "/limited")
        print(f"第 {i} 次：HTTP {status} {body.get('message') or body.get('detail')}")


if __name__ == "__main__":
    main()
