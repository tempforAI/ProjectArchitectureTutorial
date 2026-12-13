"""
v3 体验脚本：支付回调从「同步做完所有事」变成「发一条 Kafka 消息就返回」。
只用 Python 标准库。

用法：
    python scripts/demo.py                         # 测 Python 版（默认 http://localhost:8000）
    python scripts/demo.py http://localhost:8080   # 测 Java 版
"""
from __future__ import annotations

import json
import statistics
import sys
import time
import urllib.error
import urllib.request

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


def new_order(uid: int, pid: int = 3) -> dict:
    return call("POST", "/orders", {"userId": uid, "productId": pid, "quantity": 1})[1]


def pay(o: dict, mode: str = "async") -> dict:
    return call("POST", f"/payments/callback?mode={mode}",
                {"orderId": o["orderId"], "tradeNo": f"WX{o['orderId']:06d}", "amount": o["amount"]})[1]


def print_steps(r: dict) -> None:
    for s in r["steps"]:
        print(f"  - {s['step']:<28} {s['costMs']:>7} ms")
    print(f"  合计耗时 {r['costMs']} ms   duplicate={r['duplicate']}")


def wait_done(order_id: int, timeout: float = 15) -> tuple[dict, float]:
    """轮询订单，直到积分、短信、物流单号都有了"""
    start = time.perf_counter()
    while True:
        d = call("GET", f"/orders/{order_id}")[1]
        elapsed = time.perf_counter() - start
        if (d["smsSent"] >= 1 and d["trackingNo"]) or elapsed >= timeout:
            return d, elapsed * 1000
        time.sleep(0.1)


def brief(d: dict) -> str:
    return f"积分={d['userPoints']} 短信条数={d['smsSent']} 运单号={d['trackingNo']}"


show("1) 老办法：同步模式（?mode=sync），回调里把积分、短信、物流都做完")
r = pay(new_order(3001), "sync")
print_steps(r)

show("2) 新办法：异步模式（默认），回调只改状态 + 发一条消息")
o = new_order(3002)
r = pay(o)
print_steps(r)
print(f"  回调刚返回时：{brief(call('GET', '/orders/' + str(o['orderId']))[1])}")
d, waited = wait_done(o["orderId"])
print(f"  {waited:.0f} ms 后：{brief(d)}   ← 后台消费者做完了（最终一致）")

show("3) 支付平台重发了同一个回调：消息会再发一次，但消费者幂等，不会重复加积分、重复发短信")
before = call("GET", f"/orders/{o['orderId']}")[1]
r = pay(o)
print_steps(r)
call("POST", f"/admin/orders/{o['orderId']}/republish")       # 再手动重发一次，一共多了 2 条重复消息
time.sleep(3)
after = call("GET", f"/orders/{o['orderId']}")[1]
print(f"  重发前：{brief(before)}")
print(f"  重发后：{brief(after)}   ← 一模一样")

show("4) 物流公司接口挂了：支付回调照样秒回，积分短信照常，物流消费者自己重试")
call("POST", "/admin/logistics?up=false")
o = new_order(3003)
r = pay(o)
print(f"  回调耗时 {r['costMs']} ms")
time.sleep(3)
print(f"  3 秒后：{brief(call('GET', '/orders/' + str(o['orderId']))[1])}   ← 物流单还没有，消费者每秒重试一次")
call("POST", "/admin/logistics?up=true")
d, waited = wait_done(o["orderId"])
print(f"  接口恢复后 {waited:.0f} ms：{brief(d)}   ← 自动补上了")

show("5) 连续 10 笔支付回调，同步 vs 异步的响应时间")
for mode in ("sync", "async"):
    costs = [pay(new_order(4000 + i), mode)["costMs"] for i in range(10)]
    print(f"  {mode:<5}：平均 {statistics.mean(costs):7.1f} ms   最慢 {max(costs):7.1f} ms")
# 异步的 10 笔，物流消费者一笔 500 毫秒、一笔一笔地做，要几秒才能追上。等它追上再看计数器
deadline = time.time() + 20
while time.time() < deadline:
    c = call("GET", "/stats")[1]["consumers"]
    if len({v["processed"] for v in c.values()}) == 1:
        break
    time.sleep(0.5)

show("6) 消费者计数器：processed 处理了几条，duplicatesSkipped 跳过了几条重复的")
for name, c in call("GET", "/stats")[1]["consumers"].items():
    print(f"  {name:<10} {c}")
