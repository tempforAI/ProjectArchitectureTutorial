"""
v5 压测演示：大促来了，看限流、熔断、降级、秒杀各自怎么起作用。所有请求都只发给网关。
只用 Python 标准库。

    python scripts/loadtest.py                        # 默认 http://localhost:8000（Python 版）
    python scripts/loadtest.py http://localhost:8080  # Java 版
"""
from __future__ import annotations

import json
import statistics
import sys
import time
import urllib.error
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000").rstrip("/")


def call(method: str, path: str, body: dict | None = None) -> tuple[int, dict, float]:
    """返回 (状态码, 响应体, 耗时毫秒)"""
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method, headers={"Content-Type": "application/json"})
    start = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            raw, code = r.read(), r.status
    except urllib.error.HTTPError as e:
        raw, code = e.read(), e.code
    ms = (time.perf_counter() - start) * 1000
    try:
        return code, json.loads(raw) if raw else {}, ms
    except json.JSONDecodeError:
        return code, {}, ms


def title(s: str) -> None:
    print(f"\n======== {s} ========")


def p99(xs: list[float]) -> float:
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(len(xs) * 0.99))]


call("POST", "/chaos/inventory?latencyMs=0&fail=false")
call("POST", "/chaos/recommendation?latencyMs=0&fail=false")

# ------------------------------------------------------------------------------------------
title("1) 限流：200 个下单请求同时打进来（网关令牌桶：每秒 20 个，最多攒 40 个）")
time.sleep(2)                     # 让令牌桶先攒满
with ThreadPoolExecutor(50) as pool:
    results = list(pool.map(lambda i: call("POST", "/orders", {"userId": 9000 + i, "productId": 3, "quantity": 1}),
                            range(200)))
codes = Counter(code for code, _, _ in results)
ok_ms = [ms for code, _, ms in results if code == 200]
limited_ms = [ms for code, _, ms in results if code == 429]
print(f"  状态码分布：{dict(sorted(codes.items()))}   （200 = 下单成功，429 = 被网关挡回）")
print(f"  放进去的请求平均耗时 {statistics.mean(ok_ms):.1f} ms；被挡回的平均 {statistics.mean(limited_ms):.1f} ms"
      "   ← 被挡的请求根本没到订单服务")

# ------------------------------------------------------------------------------------------
title("2) 熔断：库存服务变慢（每个请求卡 2 秒），连续打开 12 次商品详情")
call("POST", "/chaos/inventory?latencyMs=2000")
for i in range(12):
    code, d, ms = call("GET", "/products/1")
    print(f"  第 {i + 1:2d} 次 {ms:7.1f} ms  库存={d.get('stock')}  {d.get('stockError', ''):<14} "
          f"熔断器={d['breakers']['inventory']}")
print("  库存服务恢复，等 5 秒（熔断器打开的时长），再请求 3 次：")
call("POST", "/chaos/inventory?latencyMs=0")
time.sleep(5.5)
for i in range(3):
    code, d, ms = call("GET", "/products/1")
    print(f"  恢复后第 {i + 1} 次 {ms:6.1f} ms  库存={d.get('stock')}  熔断器={d['breakers']['inventory']}")

# ------------------------------------------------------------------------------------------
title("3) 降级：推荐服务变慢（每个请求卡 1.5 秒），商品详情还快吗")
call("POST", "/chaos/recommendation?latencyMs=1500")
for i in range(8):
    code, d, ms = call("GET", "/products/2")
    print(f"  第 {i + 1} 次 {ms:6.1f} ms  推荐来源={d['recommendationSource']:<22} 推荐={d['recommendations']}  "
          f"熔断器={d['breakers']['recommendation']}")
call("POST", "/chaos/recommendation?latencyMs=0")

# ------------------------------------------------------------------------------------------
title("4) 秒杀：1000 个人抢 50 个限量手办（Redis 预扣名额 + Kafka 异步建单）")
code, w, _ = call("POST", "/admin/seckill/6/warmup")
print(f"  预热：Redis 里放进 {w.get('seckillStock')} 个名额")
before = call("GET", "/stats")[1]["seckill"]["persisted"]
start = time.perf_counter()
with ThreadPoolExecutor(100) as pool:
    results = list(pool.map(lambda i: call("POST", "/seckill/orders", {"userId": 20000 + i, "productId": 6}),
                            range(1000)))
cost = time.perf_counter() - start
tally = Counter("抢到" if code == 202 else d.get("error", str(code)) for code, d, _ in results)
lat = [ms for _, _, ms in results]
print(f"  结果：{dict(tally)}")
print(f"  1000 个请求总共 {cost:.2f} 秒，单个请求平均 {statistics.mean(lat):.1f} ms，P99 {p99(lat):.1f} ms")
won = tally.get("抢到", 0)
for _ in range(120):
    persisted = call("GET", "/stats")[1]["seckill"]["persisted"] - before
    if persisted >= won:
        break
    time.sleep(0.5)
print(f"  后台消费者按自己的节奏建单：{persisted} / {won} 单已落库，用时 {time.perf_counter() - start:.1f} 秒")
first = next(d for code, d, _ in results if code == 202)
print(f"  随便查一个抢到的人：{call('GET', '/seckill/requests/' + str(first['requestId']))[1]}")
print(f"  库存服务里手办的库存：{call('GET', '/products/6')[1]['stock']}   ← 一个不多卖")
