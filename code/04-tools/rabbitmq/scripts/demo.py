"""
一键体验脚本：对 Java 版或 Python 版发一组请求，把 RabbitMQ 的路由、确认、死信、延迟队列效果打印出来。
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


def call(method: str, path: str, body: dict | None = None):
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


def main() -> None:
    print(f"目标服务：{BASE}")

    title("1) 三种交换机的路由：同样是发消息，进了哪些队列由交换机类型和路由键决定")
    _, sent = call("POST", "/demo/routing")
    for s in sent:
        ex = s["exchange"].split(".", 1)[1]
        flag = "已进队列" if s["routed"] else "没有匹配的队列，被退回！"
        print(f"发到 {ex:<14} 路由键 {s['routingKey'] or '(空)':<18} broker 确认={s['confirmed']}  {flag}")
    time.sleep(1)
    _, got = call("GET", "/received")
    print()
    for q, msgs in got.items():
        print(f"队列 {q.split('.', 1)[1]:<12} 收到 {len(msgs)} 条：{[m.split(' | ')[0] or '(空)' for m in msgs]}")

    title("2) 手动确认 + 死信：处理成功就 ack，处理失败就 nack 且不重新入队 → 进死信队列")
    user = random.randint(100000, 999999)
    before = len(call("GET", "/dead")[1])
    print("发送 正常消息 +100 积分：", call("POST", "/points", {"userId": user, "amount": 100})[1])
    print("发送 毒消息   +999 积分：", call("POST", "/points", {"userId": user, "amount": 999, "poison": True})[1])
    print("发送 正常消息 +50 积分： ", call("POST", "/points", {"userId": user, "amount": 50})[1])
    time.sleep(1)
    print(f"用户 {user} 的积分：{call('GET', f'/points/{user}')[1]['points']}（100 + 50，毒消息没有生效）")
    dead = call("GET", "/dead")[1][before:]
    for d in dead:
        print(f"死信队列收到：来自 {d['fromQueue']}，原因 {d['reason']}，内容 {d['body']}")

    title("3) 延迟队列：下单后 5 秒不付款自动取消（TTL + 死信交换机）")
    _, a = call("POST", "/orders")
    _, b = call("POST", "/orders")
    print(f"下了两个订单：{a['orderId']}、{b['orderId']}，状态都是 UNPAID")
    time.sleep(2)
    print(f"2 秒后，{b['orderId']} 付款了：", call("POST", f"/orders/{b['orderId']}/pay")[1]["status"])
    print("再等 4 秒……")
    time.sleep(4)
    for o in (a, b):
        _, s = call("GET", f"/orders/{o['orderId']}")
        extra = f"（下单后 {s['closedAfterMs']} 毫秒被自动取消）" if s["closedAfterMs"] else "（已付款，超时检查什么都没做）"
        print(f"订单 {s['orderId']}：{s['status']}{extra}")


if __name__ == "__main__":
    main()
