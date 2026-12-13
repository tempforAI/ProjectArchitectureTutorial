"""
微服务范例的一键体验脚本（只用 Python 标准库，不需要装任何东西）。

用法：
    python scripts/demo.py                          # 默认通过网关 http://localhost:8080 访问
    python scripts/demo.py http://localhost:8080    # 也可以指定网关地址
    python scripts/demo.py http://localhost:8080 http://localhost:8082   # 第二个参数：库存服务地址（用来注入故障）
"""
import json
import sys
import time
import urllib.error
import urllib.request

GATEWAY = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8080"
INVENTORY = sys.argv[2] if len(sys.argv) > 2 else "http://localhost:8082"


def call(method: str, url: str, body: dict | None = None) -> tuple[int, dict | list, float, str]:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={"Content-Type": "application/json"})
    start = time.time()
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.status, json.loads(resp.read() or b"{}"), (time.time() - start) * 1000, \
                resp.headers.get("X-Request-Id", "-")
    except urllib.error.HTTPError as e:
        raw = e.read()
        try:
            payload = json.loads(raw)
        except ValueError:
            payload = {"raw": raw.decode(errors="replace")[:120]}
        return e.code, payload, (time.time() - start) * 1000, e.headers.get("X-Request-Id", "-")


def stock(pid: int) -> str:
    _, s, _, _ = call("GET", f"{GATEWAY}/api/inventory/{pid}")
    return f"{s['name']} 可售={s['available']} 已占用={s['reserved']}"


def place(pid: int, qty: int, **extra) -> None:
    code, body, ms, rid = call("POST", f"{GATEWAY}/api/orders", {"userId": 7, "productId": pid, "quantity": qty, **extra})
    msg = body.get("detail") if isinstance(body, dict) and "detail" in body else \
        f"订单 {body.get('orderRef')} 状态={body.get('status')}"
    print(f"  HTTP {code}  耗时 {ms:6.0f} ms  请求编号 {rid}  {msg}")


def chaos(delay_ms: int = 0, fail_rate: float = 0.0) -> None:
    call("POST", f"{INVENTORY}/admin/chaos", {"delayMs": delay_ms, "failRate": fail_rate})


print(f"网关：{GATEWAY}    库存服务（直连，用来注入故障）：{INVENTORY}\n")
call("POST", f"{INVENTORY}/admin/reset")      # 把库存恢复成初始数据，脚本可以反复运行

print("1) 正常下单：网关 → 订单服务 → 库存服务（HTTP 调用）")
print("  下单前：", stock(1))
place(1, 2)
print("  下单后：", stock(1))

print("\n2) 库存不足：库存服务明确拒绝，这是业务结果，返回 409")
print("  当前：", stock(3))
place(3, 5)

print("\n3) 一半成功一半失败：库存已经预留，但保存订单出错 → 订单服务调用「释放库存」做补偿")
print("  下单前：", stock(2))
place(2, 1, failAfterReserve=True)
print("  补偿后：", stock(2), "（库存回到了原样）")

print("\n4) 库存服务变慢（每个请求慢 3 秒），订单服务只等 2 秒就放弃，返回 503")
print("  下单前：", stock(1))
chaos(delay_ms=3000)
place(1, 1)
chaos(0, 0)
time.sleep(1.5)
print("  1.5 秒后：", stock(1))
print("  注意「已占用」多了 1：库存服务其实在第 3 秒做完了预留，只是订单服务没等到。")
print("  超时 ≠ 失败，超时 = 不知道。这种「占了库存却没有订单」的数据，要靠对账任务或预留超时自动释放来清理。")

print("\n5) 库存服务随机出错（50% 返回 500，每次运行结果不同），订单服务把它当成「服务不可用」")
chaos(fail_rate=0.5)
for _ in range(6):
    place(1, 1)
chaos(0, 0)

print("\n6) 订单列表只读订单服务自己的数据库：")
_, orders, _, _ = call("GET", f"{GATEWAY}/api/orders")
for o in orders[:5]:
    print(f"  #{o['id']} {o['orderRef']} {o['productName']} x{o['quantity']} {o['status']}")

print("\n试试：停掉库存服务（docker compose stop java-inventory 或 py-inventory），")
print("再访问 /api/orders：查订单照常可用，只有下单会失败。这就是「故障隔离」。")
