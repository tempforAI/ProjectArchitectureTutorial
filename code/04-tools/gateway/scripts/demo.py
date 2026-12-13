"""
一键体验入口层：Nginx → 网关 → 后端服务

只用 Python 标准库，不需要安装任何东西。

    python scripts/demo.py                         # 经过 Nginx（默认 http://localhost:8000）
    python scripts/demo.py http://localhost:8080   # 直接打 Java 网关
    python scripts/demo.py http://localhost:8090   # 直接打 Python 网关
"""
from __future__ import annotations

import json
import sys
import time
import urllib.error
import urllib.request
from collections import Counter

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000").rstrip("/")


def call(method: str, path: str, token: str | None = None, body: dict | None = None,
         headers: dict | None = None) -> tuple[int, dict, dict]:
    h = {"Content-Type": "application/json", **(headers or {})}
    if token:
        h["Authorization"] = f"Bearer {token}"
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status, dict(resp.headers), json.loads(resp.read() or b"{}")
    except urllib.error.HTTPError as e:
        raw = e.read()
        try:
            payload = json.loads(raw)
        except ValueError:
            payload = {"raw": raw.decode(errors="replace")[:80]}
        return e.code, dict(e.headers), payload


def title(s: str) -> None:
    print(f"\n{'=' * 8} {s} {'=' * 8}")


print(f"目标：{BASE}")

title("1) 负载均衡：连续查 6 次商品，看是哪个网关、哪个商品实例处理的")
gw_count, inst_count = Counter(), Counter()
for i in range(6):
    status, hdr, data = call("GET", "/api/products/1")
    gw = hdr.get("X-Gateway") or hdr.get("x-gateway")
    gw_count[gw] += 1
    inst_count[data.get("served_by")] += 1
    print(f"第 {i + 1} 次：HTTP {status}  网关={gw:<22} 商品实例={data.get('served_by')}")
print(f"网关分布：{dict(gw_count)}    商品实例分布：{dict(inst_count)}")

title("2) 鉴权：不带 token 下单 → 网关直接拒绝，请求到不了订单服务")
status, _, data = call("POST", "/api/orders", body={"product_id": 1})
print(f"HTTP {status}：{data.get('message')}")

title("3) 带 token 下单，并且故意伪造 X-User-Id: 9999")
status, _, data = call("POST", "/api/orders", token="token-alice", body={"product_id": 2, "quantity": 1},
                       headers={"X-User-Id": "9999"})
print(f"HTTP {status}：订单属于用户 {data.get('order', {}).get('user_id')}（伪造的 9999 被网关覆盖了）")
print(f"订单服务实际收到的请求头：{data.get('seen_headers')}")
print("注意：里面没有 authorization，原始 token 在网关就被拿掉了")

title("4) 限流：同一个用户 1 秒内连查 8 次订单（每秒补 2 个令牌，桶容量 4）")
time.sleep(2.5)  # 先等桶装满
codes = [call("GET", "/api/orders", token="token-bob")[0] for _ in range(8)]
print("状态码：", " ".join(map(str, codes)))
print(f"成功 {codes.count(200)} 次，被限流 {codes.count(429)} 次")
print("换一个用户不受影响：", call("GET", "/api/orders", token="token-alice")[0])

title("5) 没有匹配的路由")
status, _, data = call("GET", "/api/unknown")
print(f"HTTP {status}")
