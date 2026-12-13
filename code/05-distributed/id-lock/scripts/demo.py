"""
5.6 演示脚本：分布式 ID、超卖、Redis 锁、ZooKeeper 锁、锁过期。只用标准库。

    python scripts/demo.py                         # 测 Python 版（默认 http://localhost:8000）
    python scripts/demo.py http://localhost:8080   # 测 Java 版
"""
import json
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

BASE = sys.argv[1].rstrip("/") if len(sys.argv) > 1 else "http://localhost:8000"


def call(method: str, path: str) -> tuple[int, dict]:
    req = urllib.request.Request(BASE + path, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status, json.loads(resp.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def title(t: str) -> None:
    print("\n" + "=" * 66 + "\n" + t + "\n" + "=" * 66)


def flash_sale(lock: str, people: int = 20) -> None:
    call("POST", "/reset")
    with ThreadPoolExecutor(max_workers=people) as pool:
        results = list(pool.map(lambda _: call("POST", f"/stock/buy?lock={lock}"), range(people)))
    ok = sum(1 for code, body in results if code == 200 and body["ok"])
    sold_out = sum(1 for code, body in results if code == 200 and not body["ok"])
    no_lock = sum(1 for code, _ in results if code == 409)
    _, s = call("GET", "/stock")
    print(f"   {people} 人同时抢 10 件：抢购成功 {ok} 人，提示卖完 {sold_out} 人，没抢到锁 {no_lock} 人")
    if s["sold"] > 10:
        # 不加锁时，库存最后剩几件取决于谁最后写入，每次可能不同；卖出数量才是关键
        print(f"   最后：库存只有 10 件，却卖出了 {s['sold']} 件 → 超卖了！")
    else:
        print(f"   最后：库存还剩 {s['stock']}，实际卖出 {s['sold']} 件 → 没有超卖")


def main() -> None:
    title("1) 雪花算法：workerId 从 ZooKeeper 临时顺序节点领")
    _, body = call("GET", "/ids/snowflake?count=5")
    ids = [x["id"] for x in body["ids"]]
    print(f"   workerId 来自：{body['workerIdFrom'].split(' ')[0]} 临时顺序节点")
    print(f"   发了 {len(ids)} 个 ID，每个都是 64 位整数：{all(0 < i < 2 ** 63 for i in ids)}")
    print(f"   趋势递增：{all(a < b for a, b in zip(ids, ids[1:]))}，没有重复：{len(set(ids)) == len(ids)}")
    print(f"   拆开看：机器号都是 {body['workerId']}：{all(x['workerId'] == body['workerId'] for x in body['ids'])}")

    title("2) 号段模式：每次从 leaf_alloc 表领 10 个号")
    call("POST", "/reset")
    _, body = call("GET", "/ids/segment?count=25")
    print(f"   发出 {len(body['ids'])} 个 ID：{body['ids'][0]} 到 {body['ids'][-1]}，只访问了数据库 {body['dbCalls']} 次")

    title("3) 不加锁：先读库存、再写库存")
    flash_sale("none")

    title("4) 加 Redis 分布式锁")
    flash_sale("redis")

    title("5) 加 ZooKeeper 分布式锁")
    flash_sale("zk")

    title("6) 锁过期 + 用 DEL 释放：A 删掉了 B 的锁")
    _, body = call("POST", "/lock/expire-demo?safe=false&watchdog=false")
    for e in body["events"]:
        print(f"   {e}")

    title("7) 锁过期 + 用 Lua 脚本释放：不会误删，但 A 和 B 还是同时在干活")
    _, body = call("POST", "/lock/expire-demo?safe=true&watchdog=false")
    for e in body["events"]:
        print(f"   {e}")

    title("8) 看门狗续期 + Lua 释放：A 干多久，锁就保持多久")
    _, body = call("POST", "/lock/expire-demo?safe=true&watchdog=true")
    for e in body["events"]:
        print(f"   {e}")


if __name__ == "__main__":
    main()
