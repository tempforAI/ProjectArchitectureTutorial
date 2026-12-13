"""
一键体验脚本：对 Java 版或 Python 版发一组请求，看单体的「好处」和「代价」。
只用 Python 标准库，不需要安装任何东西。

用法：
    python scripts/demo.py                         # 默认测 Python 版（端口 8000）
    python scripts/demo.py http://localhost:8080   # 测 Java 版
"""
from __future__ import annotations

import json
import sys
import threading
import time
import urllib.error
import urllib.request

BASE = sys.argv[1].rstrip("/") if len(sys.argv) > 1 else "http://localhost:8000"


def call(method: str, path: str, body: dict | None = None) -> tuple[int, object, float]:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method, headers={"Content-Type": "application/json"})
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status, json.loads(resp.read() or b"{}"), (time.time() - t0) * 1000
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}"), (time.time() - t0) * 1000


def title(text: str) -> None:
    print(f"\n{'=' * 60}\n{text}\n{'=' * 60}")


def stock_line() -> str:
    _, products, _ = call("GET", "/products")
    return "，".join(f"{p['name']}={p['stock']}" for p in products)


def main() -> None:
    print(f"目标服务：{BASE}")
    call("POST", "/admin/reset")

    title("1) 正常下单：一次请求在一个进程里走完全部步骤")
    print("下单前库存：", stock_line())
    status, order, ms = call("POST", "/orders", {"userId": "u1", "items": [{"productId": 1, "quantity": 2}]})
    print(f"HTTP {status}，耗时 {ms:.0f} ms")
    print(f"订单 {order['id']}：原价 {order['amount']}，优惠 {order['discount']}，应付 {order['total']}")
    print("下单后库存：", stock_line())
    _, notes, _ = call("GET", "/notifications")
    print("已发通知：", notes[-1])

    title("2) 库存不足：整个事务回滚，什么都不会被扣")
    status, body, _ = call("POST", "/orders", {"userId": "u2",
                                              "items": [{"productId": 2, "quantity": 1}, {"productId": 3, "quantity": 5}]})
    print(f"HTTP {status}：{body['error']}")
    print("库存没变：", stock_line())

    title("3) 代价一：短信服务挂了，下单也跟着失败")
    call("POST", "/admin/sms-broken?broken=true")
    status, body, _ = call("POST", "/orders", {"userId": "u3", "items": [{"productId": 2, "quantity": 1}]})
    print(f"HTTP {status}：{body['error']}")
    print("库存被回滚：", stock_line())
    call("POST", "/admin/sms-broken?broken=false")
    print("一个「不那么重要」的功能出故障，拖垮了最重要的下单。2.3 节会用「事件」解开这种耦合。")

    title("4) 代价二：报表很慢，下单也被拖慢（共用一个数据库）")
    _, _, normal_ms = call("POST", "/orders", {"userId": "u4", "items": [{"productId": 2, "quantity": 1}]})
    print(f"平时下单耗时：{normal_ms:.0f} ms")
    t = threading.Thread(target=lambda: print("报表结果：", call("GET", "/reports/sales?seconds=2")[1]))
    t.start()
    time.sleep(0.2)                      # 等报表先拿到「数据库锁」
    status, order, ms = call("POST", "/orders", {"userId": "u5", "items": [{"productId": 2, "quantity": 1}]})
    print(f"报表运行期间下单：HTTP {status}，耗时 {ms:.0f} ms  ← 被报表拖慢了")
    t.join()
    print("在单体里，所有功能共用一个进程和一个数据库，一个功能的问题会传染给其他功能。")


if __name__ == "__main__":
    main()
