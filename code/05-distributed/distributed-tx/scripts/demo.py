"""
一键体验：本地消息表 + Saga（只用 Python 标准库）

    python scripts/demo.py                        # 默认测 Python 版 http://localhost:8000
    python scripts/demo.py http://localhost:8080  # 测 Java 版
"""
import json
import sys
import time
import urllib.error
import urllib.request

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000").rstrip("/")


def call(method, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, json.loads(resp.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


def state():
    return call("GET", "/outbox/state")[1]


def wait_until(pred, timeout=15.0):
    """投递和消费是异步的，轮询等一会儿"""
    end = time.time() + timeout
    while time.time() < end:
        s = state()
        if pred(s):
            return s
        time.sleep(0.3)
    return state()


def title(t):
    print("\n" + "=" * 66 + f"\n{t}\n" + "=" * 66)


def show(s):
    print(f"   订单 {s['orders']} 个｜消息：待投递 {s['outboxNew']}，已投递 {s['outboxSent']}"
          f"｜积分合计 {s['points']}｜跳过的重复消息 {s['duplicatesSkipped']}")


call("POST", "/reset")
time.sleep(1)

title("1) 反面教材：先提交订单，再直接发消息。发消息时 Kafka 刚好出错")
code, body = call("POST", "/naive/orders?failSend=true", {"userId": 1, "amount": 50})
print(f"   HTTP {code}：{body['message']}")
time.sleep(2)
s = state()
show(s)
print("   ← 订单在，积分永远是 0：两边对不上了")

call("POST", "/reset")
title("2) 本地消息表：订单和消息在同一个本地事务里，后台任务负责投递")
for amount in (100, 200, 300):
    code, body = call("POST", "/outbox/orders", {"userId": 1, "amount": amount})
    print(f"   HTTP {code}：{body['message']}")
s = wait_until(lambda s: s["points"] == 600)
show(s)

call("POST", "/reset")
title("3) Kafka 挂了：下单照常成功，消息留在本地消息表里，Kafka 恢复后自动补发")
call("POST", "/admin/relay?mode=fail")
for amount in (100, 200):
    code, body = call("POST", "/outbox/orders", {"userId": 1, "amount": amount})
    print(f"   HTTP {code}：{body['message']}")
s = wait_until(lambda s: s["maxRetries"] >= 2, timeout=5)
print("   Kafka 不可用期间：")
show(s)
print(f"   投递任务一直在重试：{'是' if s['maxRetries'] >= 2 else '否'}")
call("POST", "/admin/relay?mode=ok")
s = wait_until(lambda s: s["points"] == 300)
print("   Kafka 恢复以后：")
show(s)

call("POST", "/reset")
title("4) 消息发出去了，但还没标记「已投递」进程就挂了：下一轮会重复发")
call("POST", "/admin/relay?mode=duplicate")
code, body = call("POST", "/outbox/orders", {"userId": 1, "amount": 100})
print(f"   HTTP {code}：{body['message']}")
s = wait_until(lambda s: s["duplicatesSkipped"] >= 1 and s["outboxSent"] == 1)
show(s)
print("   ← 消息投递了两次，积分只加了一次：靠的是消费者按 eventId 去重（5.3）")

call("POST", "/reset")
title("5) Saga：创建订单 → 扣库存 → 扣款 → 创建运单，失败就倒着补偿")
cases = [("一切正常", {"failAt": "none"}),
         ("库存服务不可用", {"failAt": "inventory"}),
         ("余额不足（买 5000 元的东西）", {"amount": 5000}),
         ("扣款超时：其实钱已经扣了", {"failAt": "payment_timeout"}),
         ("物流服务失败", {"failAt": "shipping"})]
for name, req in cases:
    code, body = call("POST", "/saga/orders", {"userId": 1, "productId": 100, "quantity": 1, "amount": 100, **req})
    print(f"\n   【{name}】结果：{body['status']}")
    for line in body["trace"]:
        print(f"     {line}")
_, st = call("GET", "/saga/state")
print(f"\n   最终：库存 {st['stock']}（初始 10），余额 {st['balance']}（初始 1000），"
      f"已确认订单 {st['confirmedOrders']}，已取消订单 {st['cancelledOrders']}，卡在中间的订单 {st['pendingOrders']}")
print("   ← 只有第一单成功：库存少 1，余额少 100；其余四单全部补偿干净")
