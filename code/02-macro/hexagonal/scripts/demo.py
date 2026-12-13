"""
一键体验脚本：对 Java 版或 Python 版发一组请求。
重点体会：同一套业务核心，插上「内存」或「数据库」适配器，对外行为完全一样。
只用 Python 标准库，不需要安装任何东西。

用法：
    python scripts/demo.py                                    # 默认测 Python 版（端口 8000）
    python scripts/demo.py http://localhost:8080              # 测 Java 版
    python scripts/demo.py http://localhost:8080 after-restart  # 重启服务后，只查一下订单 1 还在不在
"""
from __future__ import annotations

import json
import sys
import urllib.error
import urllib.request

BASE = sys.argv[1].rstrip("/") if len(sys.argv) > 1 else "http://localhost:8000"
AFTER_RESTART = len(sys.argv) > 2 and sys.argv[2] == "after-restart"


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


def show_order(order_id: int) -> None:
    status, body = call("GET", f"/orders/{order_id}")
    if status == 200:
        print(f"查询订单 {order_id}：HTTP 200，用户 {body['userId']}，应付 {body['total']}")
    else:
        print(f"查询订单 {order_id}：HTTP {status}，{body['error']}")


def main() -> None:
    _, info = call("GET", "/admin/storage")
    print(f"目标服务：{BASE}")
    print(f"当前插上的存储适配器：{info['storage']}（订单仓储实现类：{info['orderRepository']}）")

    if AFTER_RESTART:
        title("重启以后：订单还在吗？")
        show_order(1)
        return

    call("POST", "/admin/reset")
    title("1) 正常下单：Web 适配器 → 下单用例 → 出站端口 → 存储适配器")
    status, order = call("POST", "/orders", {"userId": "u1", "items": [{"productId": 1, "quantity": 2}]})
    print(f"HTTP {status}：订单 {order['id']}，原价 {order['amount']}，优惠 {order['discount']}，应付 {order['total']}")

    title("2) 库存不足：业务核心判断「不够」，事务端口负责回滚")
    status, body = call("POST", "/orders", {"userId": "u2",
                                           "items": [{"productId": 2, "quantity": 1}, {"productId": 3, "quantity": 5}]})
    print(f"HTTP {status}：{body['error']}")
    _, products = call("GET", "/products")
    print("库存（鼠标已回滚）：", "，".join(f"{p['name']}={p['stock']}" for p in products))

    title("3) 参数错误 / 找不到：业务异常由 Web 适配器翻译成状态码")
    for payload in ({"userId": "u3", "items": []}, {"userId": "u3", "items": [{"productId": 99, "quantity": 1}]}):
        status, body = call("POST", "/orders", payload)
        print(f"HTTP {status}：{body['error']}")
    show_order(1)

    print("\n换一个存储适配器再跑一遍，结果应该一字不差：")
    print("  STORAGE=memory  或  STORAGE=db")


if __name__ == "__main__":
    main()
