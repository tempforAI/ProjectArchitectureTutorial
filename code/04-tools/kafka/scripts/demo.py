"""
一键体验脚本：对 Java 版或 Python 版发一组请求，把 Kafka 的几个关键行为打印出来。
只用 Python 标准库，不需要安装任何东西。

用法：
    python demo.py                         # 默认测 Python 版（端口 8000）
    python demo.py http://localhost:8080   # 测 Java 版
"""
from __future__ import annotations

import json
import random
import sys
import time
import urllib.error
import urllib.request

BASE = sys.argv[1].rstrip("/") if len(sys.argv) > 1 else "http://localhost:8000"


def call(method: str, path: str, body: dict | None = None) -> tuple[int, object]:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status, json.loads(resp.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


def title(text: str) -> None:
    print(f"\n{'=' * 64}\n{text}\n{'=' * 64}")


def wait_until(check, seconds: float = 15.0) -> None:
    """消费是异步的：消息发出去之后，要等消费者处理完才能看到结果"""
    deadline = time.time() + seconds
    while time.time() < deadline:
        if check():
            return
        time.sleep(0.3)


def settle() -> dict:
    """等统计数字稳定下来（1 秒内不再变化），再拿来做前后对比"""
    last = call("GET", "/stats")[1]
    for _ in range(30):
        time.sleep(1)
        cur = call("GET", "/stats")[1]
        if cur == last:
            return cur
        last = cur
    return last


def main() -> None:
    print(f"目标服务：{BASE}")
    user = random.randint(100000, 999999)   # 每次运行用一个新用户，积分从 0 开始，结果更清楚

    title("1) 分区与顺序：6 个订单，每个订单依次发 下单 → 支付 → 发货（不同订单的事件交错着发）")
    _, res = call("POST", f"/demo/burst?orders=6&userId={user}")
    orders = res["orders"]
    for oid, p in orders.items():
        print(f"订单 {oid} → 分区 {p}")
    wait_until(lambda: all(len(call("GET", f"/orders/{o}/timeline")[1]["events"]) == 3 for o in orders))
    print("\n通知服务按什么顺序收到每个订单的事件：")
    for oid in orders:
        _, t = call("GET", f"/orders/{oid}/timeline")
        print(f"订单 {oid}（分区 {t['partition']}）：{' → '.join(t['events'])}")
    print("同一个订单的 key 相同 → 落在同一个分区 → 顺序和发送时一致。")

    title("2) 消费者组：积分服务（2 个消费者）和通知服务（1 个消费者）各自完整地收一遍")
    wait_until(lambda: call("GET", f"/users/{user}/points")[1]["points"] >= 600)
    s = settle()
    print(f"积分服务各消费者处理过的分区：{s['pointsService']['assignment']}")
    print(f"积分服务收到 {s['pointsService']['received']} 条，通知服务收到 {s['notifyService']['received']} 条")
    if s['pointsService']['duplicatesSkipped']:
        print(f"（积分服务已跳过重复 {s['pointsService']['duplicatesSkipped']} 条：刚启动时消费者陆续加入、"
              f"分区重新分配，没来得及提交 offset 的消息会被新主人再消费一遍，幂等把它们挡住了）")
    _, p = call("GET", f"/users/{user}/points")
    print(f"用户 {user} 的积分：{p['points']}（6 个订单 × 每单 100 = 600）")

    title("3) 重复投递 + 幂等消费：处理完还没提交 offset 就「崩溃」，消息会被再投递一次")
    user2 = user + 1
    _, o = call("POST", "/orders", {"userId": user2, "amount": 300})
    before = settle()["pointsService"]
    call("POST", f"/orders/{o['orderId']}/events",
         {"type": "PAID", "userId": user2, "amount": 300, "demo": "redeliver"})
    wait_until(lambda: call("GET", "/stats")[1]["pointsService"]["duplicatesSkipped"] > before["duplicatesSkipped"])
    after = call("GET", "/stats")[1]["pointsService"]
    print(f"这次收到 {after['received'] - before['received']} 条（同一条消息来了两次），"
          f"真正处理 {after['processed'] - before['processed']} 条，"
          f"按 eventId 跳过重复 {after['duplicatesSkipped'] - before['duplicatesSkipped']} 条")
    print(f"用户 {user2} 的积分：{call('GET', f'/users/{user2}/points')[1]['points']}（支付 300，加 300，没有加两遍）")

    print("\n对照组：同样的情况，但消费者不做幂等检查")
    user3 = user + 2
    _, o = call("POST", "/orders", {"userId": user3, "amount": 300})
    call("POST", f"/orders/{o['orderId']}/events",
         {"type": "PAID", "userId": user3, "amount": 300, "demo": "redeliver-unsafe"})
    wait_until(lambda: call("GET", f"/users/{user3}/points")[1]["points"] >= 600)
    print(f"用户 {user3} 的积分：{call('GET', f'/users/{user3}/points')[1]['points']}（支付 300，却加了 600！）")

    title("4) 重试 + 死信：一条永远处理不了的「毒消息」")
    before = settle()
    _, o = call("POST", "/orders", {"userId": user, "amount": 1})
    call("POST", f"/orders/{o['orderId']}/events",
         {"type": "PAID", "userId": user, "amount": 1, "demo": "poison"})
    wait_until(lambda: call("GET", "/stats")[1]["deadLetters"] > before["deadLetters"])
    after = call("GET", "/stats")[1]
    print(f"处理失败 {after['pointsService']['failedAttempts'] - before['pointsService']['failedAttempts']} 次"
          f"（第 1 次 + 重试 2 次），然后被转进死信 topic")
    _, dlt = call("GET", "/dlt")
    last = dlt[-1]
    print(f"死信里的最新一条：key={last['key']}，错误原因：{last['error']}")

    # 毒消息之后的消息还能正常处理吗？
    _, o = call("POST", "/orders", {"userId": user, "amount": 5})
    call("POST", f"/orders/{o['orderId']}/events", {"type": "PAID", "userId": user, "amount": 5})
    wait_until(lambda: call("GET", f"/users/{user}/points")[1]["points"] == 605)
    print(f"毒消息之后的新订单照常处理，用户 {user} 的积分：{call('GET', f'/users/{user}/points')[1]['points']}（600 + 5）")
    print("一条坏消息没有卡住整个分区。")


if __name__ == "__main__":
    main()
