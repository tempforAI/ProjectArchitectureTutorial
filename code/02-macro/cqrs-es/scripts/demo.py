"""
CQRS + 事件溯源 演示脚本（只用标准库，Java 版和 Python 版通用）。

用法：python demo.py [服务地址]，默认 http://localhost:8080

会依次演示：
  1. 最终一致：写成功了，读模型晚一点才看到
  2. 事件历史 + 时光机：一个订单的完整经历，以及任意一步时的样子
  3. 业务规则在写模型里：没付款不能发货
  4. 乐观并发：基于旧版本做的决定会被拒绝
  5. 两个读模型：同一条事件流，订单列表和销售统计各算各的
  6. 重建：清空读模型，从事件重新回放，结果一模一样
"""
import json
import sys
import time
import urllib.error
import urllib.request

BASE = sys.argv[1].rstrip("/") if len(sys.argv) > 1 else "http://localhost:8080"


def call(method: str, path: str, body: dict | None = None) -> tuple[int, object]:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"null")


def show(title: str, status: int, body: object) -> None:
    print(f"  {title} -> {status} {json.dumps(body, ensure_ascii=False)}")


def step(n: int, title: str) -> None:
    print(f"\n=== {n}. {title} ===")


call("POST", "/admin/reset")

step(1, "最终一致：写成功了，读模型晚一点才看到")
call("POST", "/admin/projection-delay", {"ms": 1500})
s, r = call("POST", "/orders", {"userId": "alice", "items": [{"productId": 1, "quantity": 1},
                                                             {"productId": 2, "quantity": 2}]})
show("下单（命令端）", s, r)
a = r["orderId"]
show("马上查读模型", *call("GET", f"/query/orders/{a}"))
show("投影进度", *call("GET", "/query/status"))
time.sleep(2)
show("2 秒后再查", *call("GET", f"/query/orders/{a}"))
call("POST", "/admin/projection-delay", {"ms": 0})

step(2, "事件历史 + 时光机")
show("付款", *call("POST", f"/orders/{a}/pay", {"amount": 657}))
show("发货", *call("POST", f"/orders/{a}/ship", {"trackingNo": "SF1234567890"}))
s, h = call("GET", f"/orders/{a}/history")
print(f"  {a} 的完整历史：")
for e in h:
    print(f"    v{e['version']} {e['type']:<15} {json.dumps(e['data'], ensure_ascii=False)[:70]}")
s, v1 = call("GET", f"/orders/{a}/state?version=1")
s, now = call("GET", f"/orders/{a}/state")
print(f"  回到第 1 版时：status={v1['status']}　现在：status={now['status']}, version={now['version']}")

step(3, "业务规则在写模型里：没付款不能发货")
s, r = call("POST", "/orders", {"userId": "bob", "items": [{"productId": 3, "quantity": 1}]})
b = r["orderId"]
show(f"bob 下单 {b}", s, r)
show("直接发货", *call("POST", f"/orders/{b}/ship", {"trackingNo": "SF000"}))

step(4, "乐观并发：客服和用户同时操作")
print("  客服打开订单时看到的是第 1 版，正准备取消；同一时刻 bob 付了款")
show("bob 付款（基于第 1 版）", *call("POST", f"/orders/{b}/pay", {"amount": 1299, "expectedVersion": 1}))
show("客服取消（也基于第 1 版）", *call("POST", f"/orders/{b}/cancel",
                                        {"reason": "客服操作", "expectedVersion": 1}))
show("客服刷新后基于第 2 版再取消", *call("POST", f"/orders/{b}/cancel",
                                          {"reason": "用户要求取消", "expectedVersion": 2}))

step(5, "两个读模型，各算各的")
s, r = call("POST", "/orders", {"userId": "carol", "items": [{"productId": 1, "quantity": 2}]})
c = r["orderId"]
call("POST", f"/orders/{c}/pay", {"amount": 798})
call("POST", "/orders", {"userId": "alice", "items": [{"productId": 2, "quantity": 1}]})
time.sleep(0.3)
s, rows = call("GET", "/query/orders?userId=alice")
print("  订单列表（alice 的订单）：")
for row in rows:
    print(f"    {row['orderId']} {row['status']:<9} {row['total']:>5} 元  {row['summary']} × {row['itemCount']} 件")
s, before = call("GET", "/query/stats")
show("销售统计", s, before)

step(6, "重建：清空读模型，从第 1 个事件重新回放")
show("重建", *call("POST", "/admin/rebuild"))
s, after = call("GET", "/query/stats")
show("重建后的销售统计", s, after)
print(f"  重建前后完全一致：{before == after}")
s, evs = call("GET", "/admin/events")
print(f"  事件存储里一共 {len(evs)} 个事件：{'、'.join(e['type'] for e in evs)}")
