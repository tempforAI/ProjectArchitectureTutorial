"""
v2 体验脚本：看 Redis 在三个地方替数据库挡请求：商品详情缓存、库存预扣、热销排行。
只用 Python 标准库。

用法：
    python scripts/demo.py                         # 测 Python 版（默认 http://localhost:8000）
    python scripts/demo.py http://localhost:8080   # 测 Java 版
"""
from __future__ import annotations

import json
import sys
import urllib.error
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000").rstrip("/")


def call(method: str, path: str, body: dict | None = None) -> tuple[int, dict]:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status, json.loads(resp.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


def show(title: str) -> None:
    print(f"\n{'=' * 8} {title} {'=' * 8}")


show("1) 商品详情：第一次查数据库，之后命中缓存")
for i in range(3):
    _, d = call("GET", "/products/2")
    print(f"  第 {i + 1} 次：{d['name']} 库存={d['stock']} 来源={d['source']:<6} 耗时={d['costMs']} ms")

show("2) 查一个不存在的商品：第二次命中「空值缓存」（防穿透）")
for i in range(2):
    code, d = call("GET", "/products/999")
    print(f"  第 {i + 1} 次：HTTP {code} {d.get('error')}")

show("3) 改价格：先改数据库，再删缓存")
_, before = call("GET", "/products/3")
call("PUT", "/products/3", {"name": before["name"], "price": 49.00})
_, after1 = call("GET", "/products/3")
_, after2 = call("GET", "/products/3")
print(f"  改价前 ¥{before['price']}（{before['source']}） → 改价后第 1 次 ¥{after1['price']}（{after1['source']}）"
      f" → 第 2 次（{after2['source']}）")

show("4) 下单 + 支付，热销排行榜实时更新（Redis Sorted Set）")
for uid, pid, qty in [(1001, 1, 2), (1002, 2, 1), (1003, 1, 1), (1004, 4, 3), (1005, 3, 5)]:
    _, o = call("POST", "/orders", {"userId": uid, "productId": pid, "quantity": qty})
    call("POST", "/payments/callback", {"orderId": o["orderId"], "tradeNo": f"WX{o['orderId']:06d}", "amount": o["amount"]})
for row in call("GET", "/products/ranking")[1]:
    print(f"  第 {row['rank']} 名  {row['name']:<6} 已售 {row['sold']}")

show("5) 抢购：限量球鞋库存 10 双，30 个人同时下单（Redis 预扣挡在数据库前面）")
stats_before = call("GET", "/stats")[1]


def buy(uid: int) -> str:
    code, body = call("POST", "/orders", {"userId": uid, "productId": 5, "quantity": 1})
    return "下单成功" if code == 200 else body.get("error", str(code))


with ThreadPoolExecutor(max_workers=30) as pool:
    results = Counter(pool.map(buy, range(2001, 2031)))
stats_after = call("GET", "/stats")[1]
blocked = stats_after["ordersRejectedByRedis"] - stats_before["ordersRejectedByRedis"]
print(f"  结果={dict(results)}  剩余库存={call('GET', '/products/5')[1]['stock']}")
print(f"  其中被 Redis 直接挡掉、没碰数据库的请求：{blocked} 个")

show("6) 计数器")
print(f"  {call('GET', '/stats')[1]}")
print("\n想看压测对比：python scripts/bench.py <地址> /products/1 50 10  和  ... \"/products/1?nocache=true\" 50 10")
