"""
一键体验：服务注册发现、健康检查摘除、配置动态刷新

只用 Python 标准库，不需要安装任何东西。

    python scripts/demo.py                                   # 默认从 Java 实例 1 发起（http://localhost:8081）
    python scripts/demo.py http://localhost:8091             # 从 Python 实例 1 发起
    python scripts/demo.py http://localhost:8081 http://localhost:8500   # 第二个参数是 Consul 地址
"""
from __future__ import annotations

import json
import sys
import time
import urllib.request
from collections import Counter

APP = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8081").rstrip("/")
CONSUL = (sys.argv[2] if len(sys.argv) > 2 else "http://localhost:8500").rstrip("/")
KEY = "config/inventory-service/data"


def http(method: str, url: str, body: bytes | None = None):
    req = urllib.request.Request(url, data=body, method=method)
    with urllib.request.urlopen(req, timeout=10) as resp:
        raw = resp.read()
        try:
            return json.loads(raw)
        except ValueError:
            return raw.decode()


def title(s: str) -> None:
    print(f"\n{'=' * 8} {s} {'=' * 8}")


def call_many(n: int = 8) -> Counter:
    return Counter(http("GET", f"{APP}/call/stock/sku-1")["response"]["instance"] for _ in range(n))


def wait_until(check, timeout: float = 20.0) -> float:
    start = time.time()
    while time.time() - start < timeout:
        if check():
            return time.time() - start
        time.sleep(0.5)
    return -1


me = http("GET", f"{APP}/config")["instance"]
print(f"从实例 {me} 发起，Consul：{CONSUL}")

title("1) 服务发现：问注册中心，inventory-service 现在有哪些健康实例")
for inst in http("GET", f"{APP}/discovery/inventory-service"):
    print(f"  {inst['id']:<24} {inst['address']:<22} 语言={inst['lang']}")

title("2) 用服务名调用 8 次：负载均衡在所有健康实例之间轮流分")
print("  ", dict(call_many()))

title(f"3) 健康检查：把 {me} 弄成不健康，等 Consul 体检发现它")
http("POST", f"{APP}/admin/health?status=down")
cost = wait_until(lambda: me not in [i["id"] for i in http("GET", f"{APP}/discovery/inventory-service")])
print(f"  {cost:.1f} 秒后，{me} 从健康列表里消失了（Consul 每 5 秒体检一次）")
time.sleep(2.5)   # 再等负载均衡器的实例缓存过期（Java 版缓存 2 秒）
print("   再调用 8 次：", dict(call_many()))
http("POST", f"{APP}/admin/health?status=up")
cost = wait_until(lambda: me in [i["id"] for i in http("GET", f"{APP}/discovery/inventory-service")])
print(f"  恢复健康后 {cost:.1f} 秒，它又回到了列表里")

title("4) 配置中心：在 Consul 里打开秒杀开关，不重启任何服务")
old = http("GET", f"{CONSUL}/v1/kv/{KEY}?raw")
print("  修改前：", http("GET", f"{APP}/stock/sku-2"))
new = ('inventory:\n  low-stock-threshold: 5\n  flash-sale-enabled: true\n  banner: "双十一秒杀，全场五折"\n')
http("PUT", f"{CONSUL}/v1/kv/{KEY}", new.encode())
cost = wait_until(lambda: http("GET", f"{APP}/config")["flash_sale_enabled"] is True)
print(f"  {cost:.1f} 秒后生效：", http("GET", f"{APP}/stock/sku-2"))
time.sleep(2)
seen = {}
for _ in range(8):
    r = http("GET", f"{APP}/call/stock/sku-2")["response"]
    seen[r["instance"]] = r["banner"]
print("  其他实例也都拿到了新配置：")
for k, v in seen.items():
    print(f"    {k:<24} banner={v}")

http("PUT", f"{CONSUL}/v1/kv/{KEY}", old.encode() if isinstance(old, str) else json.dumps(old).encode())
print("\n（已把配置改回原样）")
