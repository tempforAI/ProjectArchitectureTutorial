"""
v1 体验脚本：把「逛商品 → 下单 → 支付回调 → 重复回调 → 抢购」完整走一遍。
只用 Python 标准库，不需要安装任何东西。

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


show("1) 商品列表")
_, items = call("GET", "/products")
for p in items:
    print(f"  #{p['id']} {p['name']:<6} ¥{p['price']}")

show("2) 商品详情（每次都查数据库）")
for _ in range(2):
    _, d = call("GET", "/products/1")
    print(f"  {d['name']} 库存={d['stock']} 来源={d['source']} 耗时={d['costMs']} ms")

show("3) 下单：扣库存 + 生成待支付订单（同一个事务）")
_, order = call("POST", "/orders", {"userId": 1001, "productId": 1, "quantity": 2})
print(f"  订单号={order['orderId']} 金额=¥{order['amount']} 状态={order['status']} 耗时={order['costMs']} ms")

show("4) 支付回调：改状态 + 加积分 + 发短信 + 建物流单（全部同步）")
cb = {"orderId": order["orderId"], "tradeNo": "WX20261213000001", "amount": order["amount"]}
_, r = call("POST", "/payments/callback", cb)
for s in r.get("steps", []):
    print(f"  - {s['step']:<28} {s['costMs']:>7} ms")
print(f"  合计耗时 {r['costMs']} ms   ← 用户和支付平台要等这么久")

show("5) 支付平台重发了同一个回调（幂等）")
_, r2 = call("POST", "/payments/callback", cb)
print(f"  duplicate={r2['duplicate']}  {r2['message']}  耗时={r2['costMs']} ms")

show("6) 查订单：积分、短信、物流单号都有了")
_, o = call("GET", f"/orders/{order['orderId']}")
print(f"  状态={o['status']} 用户积分={o['userPoints']} 短信条数={o['smsSent']} 运单号={o['trackingNo']}")

show("7) 抢购：限量球鞋库存 10 双，30 个人同时下单")
before = call("GET", "/products/5")[1]["stock"]


def buy(uid: int) -> str:
    code, body = call("POST", "/orders", {"userId": uid, "productId": 5, "quantity": 1})
    return "下单成功" if code == 200 else body.get("error", str(code))


with ThreadPoolExecutor(max_workers=30) as pool:
    results = Counter(pool.map(buy, range(2001, 2031)))
after = call("GET", "/products/5")[1]["stock"]
print(f"  抢购前库存={before}  结果={dict(results)}  抢购后库存={after}（不会是负数）")
