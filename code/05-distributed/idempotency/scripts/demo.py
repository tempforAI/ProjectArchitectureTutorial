"""
幂等一键体验脚本：只用 Python 标准库，不需要安装任何东西。

    python scripts/demo.py                         # 测 Python 版（默认 http://localhost:8000）
    python scripts/demo.py http://localhost:8080   # 测 Java 版

每个演示都用多线程「同时」发出好几个一模一样的请求，模拟用户连点、网关重试、消息重投。
"""
from __future__ import annotations

import json
import sys
import threading
import urllib.error
import urllib.request
import uuid
from collections import Counter

BASE = sys.argv[1].rstrip("/") if len(sys.argv) > 1 else "http://localhost:8000"
ORDER = {"userId": 1, "productId": 100, "amount": 99.0}


def call(method: str, path: str, body=None, headers=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method,
                                 headers={"Content-Type": "application/json", **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, json.loads(resp.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def concurrently(n: int, fn):
    """n 个线程同时执行 fn，返回所有结果"""
    results, start = [None] * n, threading.Barrier(n)

    def worker(i):
        start.wait()                 # 所有线程准备好后一起出发，尽量「同时」
        results[i] = fn()

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(n)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    return results


def title(s):
    print("\n" + "=" * 66 + f"\n{s}\n" + "=" * 66)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    print(f"测试目标：{BASE}")
    call("POST", "/reset")

    title("1) 没做幂等：先查有没有、没有再插入。同一个幂等键，10 个请求同时到")
    key = uuid.uuid4().hex
    rs = concurrently(10, lambda: call("POST", "/orders/naive", ORDER, {"Idempotency-Key": key}))
    print(f"   返回的订单号：{sorted({b['orderId'] for _, b in rs})}")
    print(f"   数据库里的订单数：{call('GET', '/orders/count')[1]['naiveOrders']}  ← 应该是 1，结果重复下单了！")

    title("2) 幂等键 + 唯一索引：同一个幂等键，10 个请求同时到")
    key = uuid.uuid4().hex
    rs = concurrently(10, lambda: call("POST", "/orders", ORDER, {"Idempotency-Key": key}))
    print(f"   HTTP 状态码：{dict(Counter(s for s, _ in rs))}（201 = 第一次创建，200 = 重复请求）")
    print(f"   返回的订单号：{sorted({b['orderId'] for _, b in rs})}  ← 大家拿到的是同一个订单")
    print(f"   数据库里的订单数：{call('GET', '/orders/count')[1]['orders']}")
    order_id = rs[0][1]["orderId"]

    title("3) Token 机制：领一个令牌，然后连点 5 次「提交订单」")
    token = call("POST", "/tokens")[1]["token"]
    print(f"   领到令牌：{token[:12]}...")
    rs = concurrently(5, lambda: call("POST", "/orders/submit", ORDER, {"X-Order-Token": token}))
    for s, b in sorted(rs, key=lambda x: x[0]):
        print(f"   HTTP {s}：{b['message']}")

    title(f"4) 状态机：支付平台对订单 {order_id} 的支付回调，同时来了 5 次")
    rs = concurrently(5, lambda: call("POST", f"/orders/{order_id}/pay"))
    for s, b in sorted(rs, key=lambda x: not x[1].get("firstTime", False)):
        print(f"   HTTP {s}：{b['message']}")
    s, b = call("POST", f"/orders/{order_id}/cancel")
    print(f"   支付之后再取消：HTTP {s}：{b['message']}")

    title("5) 消息消费去重：「给用户 1 加 100 积分」这条消息被重复投递了 3 次")
    msg = {"messageId": "msg-" + uuid.uuid4().hex[:8], "userId": 1, "points": 100}
    for i in range(3):
        s, b = call("POST", "/mq/points?dedup=false", msg)
    print(f"   不去重：积分 = {b['totalPoints']}  ← 应该是 100，多加了 200")
    call("POST", "/reset")
    rs = concurrently(3, lambda: call("POST", "/mq/points", msg))
    for s, b in sorted(rs, key=lambda x: not x[1]["processed"]):
        print(f"   {'处理' if b['processed'] else '跳过'}：{b['message']}")
    print(f"   去重后：积分 = {call('GET', '/users/1/points')[1]['points']}")


if __name__ == "__main__":
    main()
