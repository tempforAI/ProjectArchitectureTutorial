"""
事件驱动范例的一键体验脚本（只用 Python 标准库）。

用法：
    python scripts/demo.py                 # 默认：订单 8080、库存 8081、积分 8082、通知 8083、统计 8084
    python scripts/demo.py localhost 8080  # 指定主机和起始端口
"""
import json
import sys
import time
import urllib.error
import urllib.request

HOST = sys.argv[1] if len(sys.argv) > 1 else "localhost"
BASE = int(sys.argv[2]) if len(sys.argv) > 2 else 8080
URL = {name: f"http://{HOST}:{BASE + i}" for i, name in
       enumerate(["order", "inventory", "points", "notification", "analytics"])}


def call(method: str, url: str, body: dict | None = None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.loads(resp.read())


def state(name: str) -> dict:
    return call("GET", URL[name] + "/state")


def place(user: int, product: int, qty: int, amount: float) -> dict:
    start = time.time()
    r = call("POST", URL["order"] + "/orders", {"userId": user, "productId": product, "quantity": qty, "amount": amount})
    r["roundTripMs"] = round((time.time() - start) * 1000, 1)
    return r


def show(title: str) -> None:
    inv, pts, ntf = state("inventory"), state("points"), state("notification")
    print(f"  [{title}] 库存服务已处理 {inv['processed']} 条，库存 {inv['stock']}")
    print(f"  [{title}] 积分服务已处理 {pts['processed']} 条，积分 {pts['points']}")
    print(f"  [{title}] 通知服务已处理 {ntf['processed']} 条")


def wait_until(name: str, processed: int, timeout: float = 20) -> None:
    end = time.time() + timeout
    while time.time() < end and state(name)["processed"] < processed:
        time.sleep(0.3)


print("1) 下一单：订单服务只发一个 OrderCreated 事件，库存、积分、通知各自订阅")
before = {n: state(n)["processed"] for n in ("inventory", "points", "notification")}
r = place(user=7, product=1, qty=2, amount=199)
print(f"  下单返回：{r['orderId']}，订单服务内部耗时 {r['costMs']} ms")
for n in before:
    wait_until(n, before[n] + 1)
show("约 1 秒后")

print("\n2) 连下 5 单：通知服务每条要 1 秒，但下单接口一点都不慢")
costs = [place(user=8, product=2, qty=1, amount=59)["roundTripMs"] for _ in range(5)]
print(f"  5 次下单的耗时（毫秒）：{costs}")
print(f"  刚下完单时，通知服务只处理了 {state('notification')['processed']} 条：它在慢慢追，事件在 Kafka 里排队")
wait_until("notification", before["notification"] + 6)
print(f"  几秒后，通知服务处理到了 {state('notification')['processed']} 条：一条都没少")

print("\n3) 积分服务「下线」（暂停消费），期间又下了 3 单")
call("POST", URL["points"] + "/admin/pause")
p0 = state("points")["processed"]
for _ in range(3):
    place(user=9, product=3, qty=1, amount=300)
time.sleep(2)
print(f"  下单全部成功。积分服务暂停中，已处理条数还是 {state('points')['processed']}")
call("POST", URL["points"] + "/admin/resume")
wait_until("points", p0 + 3)
print(f"  恢复后：已处理 {state('points')['processed']} 条，用户 9 的积分 = {state('points')['points'].get('9')}"
      "（离线期间的 3 单都补上了）")

print("\n4) 同一个事件被投递了两次：订阅者按 eventId 去重（幂等）")
stock_before = state("inventory")["stock"]
call("POST", URL["order"] + f"/admin/republish/{r['orderId']}")
time.sleep(2)
inv = state("inventory")
print(f"  库存服务跳过的重复事件：{inv['duplicatesSkipped']} 条；库存前后：{stock_before} → {inv['stock']}（没有重复扣）")

print("\n5) 新加一个统计服务：从 Kafka 里补读全部历史事件")
try:
    a = state("analytics")
    print(f"  统计服务已处理 {a['processed']} 条（就是历史上的全部订单，重复的已跳过），各商品销售额：{a['salesByProduct']}")
except (urllib.error.URLError, ConnectionError):
    print("  统计服务还没启动。启动它：docker compose --profile java-analytics up -d（或 python-analytics），")
    print("  然后再运行一次本脚本，看它是不是把上线之前的订单也统计进去了。")
