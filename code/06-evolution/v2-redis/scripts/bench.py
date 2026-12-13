"""
一个最简单的并发压测脚本：N 个线程不停地请求同一个接口，跑若干秒，统计每秒请求数（QPS）和响应时间分位数。
只用 Python 标准库。它不如 wrk、JMeter、k6 专业，但足够看出「加缓存前后」的数量级差别。

用法：
    python scripts/bench.py <基础地址> [路径] [并发数] [秒数]
例如：
    python scripts/bench.py http://localhost:8000 /products/1 50 10
    python scripts/bench.py http://localhost:8000 "/products/1?nocache=true" 50 10
"""
from __future__ import annotations

import http.client
import statistics
import sys
import threading
import time
from urllib.parse import urlparse

base = urlparse(sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000")
path = sys.argv[2] if len(sys.argv) > 2 else "/products/1"
concurrency = int(sys.argv[3]) if len(sys.argv) > 3 else 50
seconds = float(sys.argv[4]) if len(sys.argv) > 4 else 10

latencies: list[float] = []
errors = 0
lock = threading.Lock()
deadline = 0.0


def worker() -> None:
    global errors
    conn = http.client.HTTPConnection(base.hostname, base.port or 80, timeout=30)   # 每个线程复用一个连接
    mine, bad = [], 0
    while time.perf_counter() < deadline:
        t = time.perf_counter()
        try:
            conn.request("GET", path)
            resp = conn.getresponse()
            resp.read()
            if resp.status != 200:
                bad += 1
            mine.append((time.perf_counter() - t) * 1000)
        except Exception:
            bad += 1
            conn.close()
            conn = http.client.HTTPConnection(base.hostname, base.port or 80, timeout=30)
    with lock:
        latencies.extend(mine)
        errors += bad


# 先预热 1 秒（让缓存、JIT、连接池都准备好），再正式计时
deadline = time.perf_counter() + 1
threads = [threading.Thread(target=worker) for _ in range(concurrency)]
[t.start() for t in threads]
[t.join() for t in threads]
latencies.clear()
errors = 0

deadline = time.perf_counter() + seconds
threads = [threading.Thread(target=worker) for _ in range(concurrency)]
[t.start() for t in threads]
[t.join() for t in threads]

latencies.sort()
n = len(latencies)
q = statistics.quantiles(latencies, n=100) if n >= 100 else [0] * 99
print(f"目标：{base.geturl()}{path}   并发 {concurrency}   持续 {seconds:.0f} 秒")
print(f"总请求 {n}   失败 {errors}   QPS {n / seconds:.0f}")
print(f"平均 {statistics.mean(latencies):.1f} ms   P50 {q[49]:.1f} ms   P95 {q[94]:.1f} ms   P99 {q[98]:.1f} ms")
