"""
一键体验脚本：对 Java 版或 Python 版发一组请求，看模块之间怎么协作。
请同时盯着服务端控制台：通知模块会打印 [notification] 日志。
只用 Python 标准库，不需要安装任何东西。

用法：
    python scripts/demo.py                         # 默认测 Python 版（端口 8000）
    python scripts/demo.py http://localhost:8080   # 测 Java 版
"""
from __future__ import annotations

import json
import sys
import time
import urllib.error
import urllib.request

BASE = sys.argv[1].rstrip("/") if len(sys.argv) > 1 else "http://localhost:8000"


def call(method: str, path: str, body: dict | None = None) -> tuple[int, object]:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status, json.loads(resp.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


def wait_for(path: str, count: int, timeout: float = 5.0) -> list:
    """事件是异步处理的，所以要稍等一下再看结果"""
    end = time.time() + timeout
    while True:
        _, body = call("GET", path)
        if len(body) == count or time.time() > end:
            return body
        time.sleep(0.1)


def title(text: str) -> None:
    print(f"\n{'=' * 60}\n{text}\n{'=' * 60}")


def main() -> None:
    print(f"目标服务：{BASE}")
    call("POST", "/admin/reset")

    title("1) 正常下单：order 模块发布 OrderPlaced 事件，notification 模块收到后发短信")
    status, order = call("POST", "/orders", {"userId": "u1", "items": [{"productId": 1, "quantity": 2}]})
    print(f"HTTP {status}：订单 {order['id']}，应付 {order['total']}")
    print("短信：", wait_for("/notifications", 1))

    title("2) 库存不足：扣库存、写订单、登记事件在同一个事务里，一起回滚")
    status, body = call("POST", "/orders", {"userId": "u2",
                                           "items": [{"productId": 2, "quantity": 1}, {"productId": 3, "quantity": 5}]})
    print(f"HTTP {status}：{body['error']}")
    print("库存（鼠标没被扣）：", call("GET", "/inventory")[1])
    print("待处理事件：", call("GET", "/admin/events/incomplete")[1])

    title("3) 短信服务挂了：下单照样成功，事件留在登记表里，不会丢")
    call("POST", "/admin/sms-broken?broken=true")
    status, order = call("POST", "/orders", {"userId": "u3", "items": [{"productId": 2, "quantity": 1}]})
    print(f"HTTP {status}：订单 {order['id']}，应付 {order['total']}")
    pending = wait_for("/admin/events/incomplete", 1)
    print(f"待处理事件：{len(pending)} 个，类型 {[p['eventType'].split('.')[-1] for p in pending]}")
    print("短信（还是只有 1 条）：", len(call("GET", "/notifications")[1]))

    title("4) 修好短信服务，把没处理的事件重发一次")
    call("POST", "/admin/sms-broken?broken=false")
    print("重发：", call("POST", "/admin/events/resubmit")[1])
    print("短信：", wait_for("/notifications", 2))
    print("待处理事件：", wait_for("/admin/events/incomplete", 0))

    print("\n模块边界有没有被破坏，交给工具自动检查：")
    print("  Java：  cd java && mvn test          （Spring Modulith 的 ApplicationModules.verify）")
    print("  Python：cd python && lint-imports    （import-linter）")


if __name__ == "__main__":
    main()
