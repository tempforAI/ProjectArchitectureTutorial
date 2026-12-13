"""
一键体验脚本：对 Java 版或 Python 版发一组请求。
请同时盯着服务端的控制台：每个请求都会打印它依次经过了哪几层。
只用 Python 标准库，不需要安装任何东西。

用法：
    python scripts/demo.py                         # 默认测 Python 版（端口 8000）
    python scripts/demo.py http://localhost:8080   # 测 Java 版
"""
from __future__ import annotations

import json
import sys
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


def title(text: str) -> None:
    print(f"\n{'=' * 60}\n{text}\n{'=' * 60}")


def main() -> None:
    print(f"目标服务：{BASE}（请同时看服务端控制台里每一层打印的日志）")
    call("POST", "/admin/reset")

    title("1) 正常下单：请求依次经过 表现层 → 业务层 → 数据访问层")
    status, order = call("POST", "/orders", {"userId": "u1", "items": [{"productId": 1, "quantity": 2}]})
    print(f"HTTP {status}：订单 {order['id']}，原价 {order['amount']}，优惠 {order['discount']}，应付 {order['total']}")

    title("2) 业务错误：业务层只说「库存冲突」，由表现层翻译成 HTTP 409")
    status, body = call("POST", "/orders", {"userId": "u2",
                                           "items": [{"productId": 2, "quantity": 1}, {"productId": 3, "quantity": 5}]})
    print(f"HTTP {status}：{body['error']}")
    _, products = call("GET", "/products")
    print("库存（鼠标已回滚）：", "，".join(f"{p['name']}={p['stock']}" for p in products))

    title("3) 参数错误 / 找不到")
    for payload in ({"userId": "u3", "items": []}, {"userId": "u3", "items": [{"productId": 99, "quantity": 1}]}):
        status, body = call("POST", "/orders", payload)
        print(f"HTTP {status}：{body['error']}")
    status, body = call("GET", "/orders/1")
    print(f"查询订单 1：HTTP {status}，应付 {body['total']}")
    _, notes = call("GET", "/notifications")
    print("已发通知：", notes)

    print("\n分层守住了「谁该干什么」。想看规则怎么被自动检查：")
    print("  Java：  cd java && mvn test          （ArchUnit）")
    print("  Python：cd python && lint-imports    （import-linter）")


if __name__ == "__main__":
    main()
