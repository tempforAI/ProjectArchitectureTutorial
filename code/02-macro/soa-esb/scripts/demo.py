"""
一键体验脚本：对 Java 版或 Python 版的三个程序发一组请求。
只用 Python 标准库，不需要安装任何东西。

用法：
    python scripts/demo.py           # 测 Python 版：总线 8000、订单 8001、ERP 8002
    python scripts/demo.py java      # 测 Java 版：  总线 8080、订单 8081、ERP 8082
    python scripts/demo.py 18110     # 自定义：总线 18110、订单 18111、ERP 18112
"""
from __future__ import annotations

import json
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

arg = sys.argv[1] if len(sys.argv) > 1 else "python"
BASE_PORT = {"python": 8000, "java": 8080}.get(arg) or int(arg)
BUS, ORDER, ERP = (f"http://localhost:{BASE_PORT + i}" for i in range(3))


def call(method: str, url: str, body: dict | None = None) -> tuple[int, object]:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status, json.loads(resp.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


def order(user: str, items: list[tuple[int, int]]) -> tuple[int, object]:
    return call("POST", ORDER + "/orders",
                {"userId": user, "items": [{"productId": p, "quantity": q} for p, q in items]})


def bus_log(n: int) -> None:
    _, msgs = call("GET", BUS + f"/bus/messages?limit={n}")
    for m in msgs:
        print(f"    总线日志：{m['service']:<22} {m['convert']}  HTTP {m['status']}  {m['ms']}ms")


def title(text: str) -> None:
    print(f"\n{'=' * 64}\n{text}\n{'=' * 64}")


def main() -> None:
    print(f"总线 {BUS} ｜ 订单系统 {ORDER} ｜ ERP {ERP}")
    for url in (BUS + "/bus/admin/reset", ORDER + "/admin/reset", ERP + "/admin/reset"):
        call("POST", url)

    title("1) 正常下单：订单系统说 JSON，总线翻译成 XML 交给 ERP")
    status, o = order("u1", [(1, 2)])
    print(f"HTTP {status}：订单 {o['id']}，原价 {o['amount']}，优惠 {o['discount']}，应付 {o['total']}")
    bus_log(2)

    title("2) 库存不足：没有共享数据库，只能靠「补偿」把扣掉的库存还回去")
    status, body = order("u2", [(2, 1), (3, 5)])
    print(f"HTTP {status}：{body['error']}")
    bus_log(5)
    _, p = call("POST", BUS + "/bus/call/inventory.getProduct", {"productId": 2})
    print(f"    通过总线查鼠标库存：{p['stock']}（已经还回去了）")

    title("3) 运行时改路由：ERP 搬家了，只改总线上的一个地址")
    _, routes = call("GET", BUS + "/bus/routes")
    old = routes["endpoints"]["erp"]
    call("PUT", BUS + "/bus/endpoints/erp", {"url": "http://localhost:1/erp"})
    status, body = order("u3", [(1, 1)])
    print(f"地址填错了：HTTP {status}：{body['error']}   ← 改一处，所有调用方一起受影响")
    call("PUT", BUS + "/bus/endpoints/erp", {"url": old})
    status, o = order("u3", [(1, 1)])
    print(f"改回正确地址：HTTP {status}：订单 {o['id']}，订单系统一行代码没改")

    title("4) 瓶颈：6 个订单同时到达，总线只有 2 个工人")
    started = time.time()
    with ThreadPoolExecutor(6) as pool:
        results = list(pool.map(lambda i: order(f"c{i}", [(1, 1)]), range(6)))
    elapsed = round((time.time() - started) * 1000)
    _, st = call("GET", BUS + "/bus/stats")
    print(f"成功 {sum(1 for s, _ in results if s == 200)} 单，总耗时约 {elapsed} ms，"
          f"总线上最多同时有 {st['maxWaiting']} 个调用在排队")
    print("    单独下一单约 400 ms（两次 ERP 调用）。6 单一起来，总线一次只处理 2 个调用，其余排队：")
    print("    总线的处理能力，就是全公司系统间调用的上限")

    title("5) 总线挂了：所有系统都好好的，但谁也调不通谁")
    call("POST", BUS + "/bus/admin/power?up=false")
    status, body = order("u4", [(1, 1)])
    print(f"下单：HTTP {status}：{body['error']}")
    req = urllib.request.Request(ERP + "/erp", data=b"<getProduct><productId>1</productId></getProduct>",
                                 method="POST", headers={"Content-Type": "application/xml"})
    with urllib.request.urlopen(req, timeout=10) as resp:
        print(f"绕过总线直接问 ERP：HTTP {resp.status} {resp.read().decode()}")
    call("POST", BUS + "/bus/admin/power?up=true")
    print("总线恢复。总线是整个公司的单点：它要高可用、要集群，否则一挂全挂。")


if __name__ == "__main__":
    main()
