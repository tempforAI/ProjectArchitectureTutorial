"""
v4 体验脚本：所有请求都只发给网关，看拆成三个服务以后发生了什么。
只用 Python 标准库。

用法：
    python scripts/demo.py                         # 测 Python 版网关（默认 http://localhost:8000）
    python scripts/demo.py http://localhost:8080   # 测 Java 版网关
"""
from __future__ import annotations

import json
import sys
import time
import urllib.error
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000").rstrip("/")


def call(method: str, path: str, body: dict | None = None) -> tuple[int, dict, dict]:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status, json.loads(resp.read()), dict(resp.headers)
    except urllib.error.HTTPError as e:
        raw = e.read()
        try:
            body = json.loads(raw) if raw else {}
        except ValueError:
            body = {"raw": raw[:80].decode(errors="replace")}
        return e.code, body, dict(e.headers)


def show(title: str) -> None:
    print(f"\n{'=' * 8} {title} {'=' * 8}")


def stock_of(pid: int) -> int:
    return call("GET", f"/products/{pid}")[1]["stock"]


show("1) 商品详情：商品服务查自己的库，再调库存服务拿库存")
code, d, h = call("GET", "/products/2")
print(f"  {d['name']} ¥{d['price']} 库存={d['stock']} servedBy={d['servedBy']}  X-Request-Id={h.get('X-Request-Id') or h.get('x-request-id')}")

show("2) 下单 → 支付 → 履约：订单服务调商品服务拿价格，调库存服务扣库存，支付后发 Kafka 消息")
code, o, _ = call("POST", "/orders", {"userId": 5001, "productId": 3, "quantity": 2})
print(f"  下单：订单号={o['orderId']} 状态={o['status']} 金额=¥{o['amount']} 耗时={o['costMs']} ms（多了两次网络调用）")
code, r, _ = call("POST", "/payments/callback", {"orderId": o["orderId"], "tradeNo": f"WX{o['orderId']:06d}",
                                                 "amount": o["amount"]})
print(f"  支付回调：duplicate={r['duplicate']} 耗时={r['costMs']} ms")
for _ in range(100):
    d = call("GET", f"/orders/{o['orderId']}")[1]
    if d["trackingNo"]:
        break
    time.sleep(0.1)
print(f"  履约：状态={d['status']} 积分={d['userPoints']} 短信条数={d['smsSent']} 运单号={d['trackingNo']}")

show("3) 抢购：限量球鞋库存 10 双，30 个人同时下单（扣库存现在是一次跨服务调用）")


def buy(uid: int) -> str:
    code, body, _ = call("POST", "/orders", {"userId": uid, "productId": 5, "quantity": 1})
    return "下单成功" if code == 200 else body.get("error", str(code))


with ThreadPoolExecutor(max_workers=30) as pool:
    results = Counter(pool.map(buy, range(6001, 6031)))
print(f"  结果={dict(results)}  剩余库存={stock_of(5)}")

show("4) 补偿：库存扣完以后，订单服务自己出错了（Saga 的「撤销」）")
before = stock_of(1)
call("POST", "/admin/fail-after-deduct?on=true")
code, err, _ = call("POST", "/orders", {"userId": 5002, "productId": 1, "quantity": 3})
call("POST", "/admin/fail-after-deduct?on=false")
print(f"  下单返回 HTTP {code}：{err.get('error')}")
print(f"  机械键盘库存：出错前 {before} → 现在 {stock_of(1)}   ← 扣掉的 3 件已经还回去了")

show("5) 网关只开放该开放的：库存服务的接口外面访问不到")
code, body, _ = call("GET", "/inventory/1")
print(f"  GET /inventory/1 → HTTP {code}")

show("6) 绞杀者模式：还没迁走的热销榜，网关继续转给旧单体")
code, body, _ = call("GET", "/products/ranking")
print(f"  GET /products/ranking → HTTP {code} {body.get('error', '')}   ← 旧单体没启动，所以失败；启动 v3 并设置 LEGACY_URL 就通了")
