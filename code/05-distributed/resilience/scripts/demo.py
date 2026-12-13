"""
一键体验：熔断、降级、限流（只用 Python 标准库）

    python scripts/demo.py                        # 默认测 Python 版 http://localhost:8000
    python scripts/demo.py http://localhost:8080  # 测 Java 版
"""
import json
import sys
import threading
import time
import urllib.error
import urllib.request

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000").rstrip("/")


def call(method, path):
    req = urllib.request.Request(BASE + path, data=b"" if method == "POST" else None, method=method)
    start = time.time()
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            code, body = resp.status, json.loads(resp.read() or b"{}")
    except urllib.error.HTTPError as e:
        code, body = e.code, json.loads(e.read() or b"{}")
    return code, body, time.time() - start


def title(t):
    print("\n" + "=" * 66 + f"\n{t}\n" + "=" * 66)


def product(i):
    _, b, cost = call("GET", "/products/1")
    wait = "立即返回" if cost < 0.2 else "等了约 0.5 秒"
    src = {"live": "实时推荐", "fallback": "兜底热销榜", "degraded": "降级"}[b["source"]]
    reason = f"（{b['reason']}）" if b["reason"] else ""
    print(f"   第 {i:>2} 次：{wait}，{src}{reason}，熔断器 {b['breakerState']}")


call("POST", "/admin/reset")

title("1) 推荐服务正常")
for i in range(1, 4):
    product(i)

title("2) 推荐服务变慢（每次 2 秒）：前 5 次各等 0.5 秒超时，之后熔断器跳闸，立即返回兜底")
call("POST", "/admin/reset")              # 清空熔断器的统计，让效果更清楚
call("POST", "/admin/downstream?mode=slow")
for i in range(1, 11):
    product(i)

title("3) 推荐服务恢复，等熔断器冷却 3 秒：放 3 个试探请求，都成功就恢复 CLOSED")
call("POST", "/admin/downstream?mode=ok")
time.sleep(3.5)
for i in range(1, 5):
    product(i)

title("4) 推荐服务直接报错：熔断；冷却后试探还是失败，再次 OPEN")
call("POST", "/admin/downstream?mode=fail")
for i in range(1, 7):
    product(i)
time.sleep(3.5)
print("   …… 3 秒后 ……")
for i in range(7, 11):
    product(i)

title("5) 大促：手动打开降级开关，不再调用推荐服务")
call("POST", "/admin/reset")
call("POST", "/admin/degrade?on=true")
for i in range(1, 3):
    product(i)
call("POST", "/admin/degrade?on=false")

title("6) 秒杀限流：12 个人同时抢（令牌桶容量 5，每秒补 1 个）")
codes = []
lock = threading.Lock()
barrier = threading.Barrier(12)


def grab():
    barrier.wait()
    c, _, _ = call("POST", "/flash-sale")
    with lock:
        codes.append(c)


ts = [threading.Thread(target=grab) for _ in range(12)]
[t.start() for t in ts]
[t.join() for t in ts]
print(f"   抢购成功（200）：{codes.count(200)} 个，被限流（429）：{codes.count(429)} 个")
time.sleep(2.5)
later = [call("POST", "/flash-sale")[0] for _ in range(3)]
print(f"   2.5 秒后又来 3 个：成功 {later.count(200)} 个，被限流 {later.count(429)} 个（这段时间只补了 2 个令牌）")
